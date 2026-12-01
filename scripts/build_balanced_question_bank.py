"""Build the requested 2000/800/200 published bank from reviewed local questions.

The release is deterministic and idempotent.  Every generated item records the
published source question version from which its teaching content was derived.
Subjective items are practice-only and are never consumed by automatic tests.
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))

from app.core.db import audit, dump, insert, now, one, rows, transaction
from app.services.curriculum_governance import check_question

RELEASE = 'balanced-question-bank-2026-11-29-v2'
TARGETS = {'choice': 2000, 'fill': 800, 'subjective': 200}
PROVENANCE = (
    '由本地已发布题目按相同课程与知识点派生；保留来源题目版本。'
    '选择题、填空题通过结构校验；主观题仅供教师布置并人工评分，未冒充统考真题。'
)


def latest(db, kind):
    return rows(db, '''SELECT v.*,s.name AS skill_name FROM learning_question_versions v
        JOIN curriculum_catalog_skills s ON s.id=v.skill_id
        WHERE v.status='published' AND v.kind=:k
        AND NOT EXISTS(SELECT 1 FROM learning_question_versions n
            WHERE n.question_id=v.question_id AND n.status='published' AND n.version>v.version)
        ORDER BY v.course_id,v.skill_id,v.phase,v.question_id''', k=kind)


def balanced_sources(items, limit):
    """Round-robin by course, then knowledge point, before reusing a skill."""
    courses = {}
    for item in items:
        bucket = courses.setdefault(item['course_id'], [])
        if not any(existing['skill_id'] == item['skill_id'] for existing in bucket):
            bucket.append(item)
    selected = []
    depth = 0
    course_ids = sorted(courses)
    while len(selected) < limit:
        added = False
        for course_id in course_ids:
            if depth < len(courses[course_id]):
                selected.append(courses[course_id][depth])
                added = True
                if len(selected) == limit:
                    return selected
        if not added:
            break
        depth += 1
    used = {item['id'] for item in selected}
    selected.extend(item for item in items if item['id'] not in used)
    return selected[:limit]


def add(db, owner, kind, sequence, source, prompt, options, answer, explanation, transformation):
    qid = f'balanced2-20261129-{kind}-{sequence:04d}'
    vid = qid + '-v1'
    if one(db, 'SELECT id FROM learning_question_versions WHERE id=:i', i=vid):
        return False
    insert(db, 'learning_questions', id=qid, course_id=source['course_id'],
           owner_id=owner, created_at=now())
    insert(db, 'learning_question_versions', id=vid, question_id=qid,
           course_id=source['course_id'], skill_id=source['skill_id'], version=1,
           phase='practice' if kind in ('fill', 'subjective') else source['phase'],
           kind=kind, prompt=prompt, options=dump(options), answer=answer,
           explanation=explanation,
           source=f'{PROVENANCE} 来源版本：{source["id"]}；原来源：{source["source"]}',
           status='published', reviewer_id=None, created_at=now())
    validation = check_question(db, vid)
    if validation['status'] != 'passed':
        raise ValueError(f'Generated question failed structure validation: {vid}')
    insert(db, 'question_derivations', question_version_id=vid,
           source_question_version_id=source['id'], transformation=transformation,
           created_at=now())
    insert(db, 'learning_bank_release_items', release_id=RELEASE,
           question_version_id=vid)
    return True


def choice_options(source, fill_pool):
    accepted = json.loads(source['options'])
    correct = accepted[0].strip()
    distractors = []
    for other in fill_pool:
        if other['id'] == source['id'] or other['course_id'] != source['course_id']:
            continue
        for candidate in json.loads(other['options']):
            candidate = candidate.strip()
            if candidate and candidate != correct and candidate not in distractors:
                distractors.append(candidate)
                if len(distractors) == 3:
                    return [correct] + distractors
    for fallback in ('条件不足，无法作答', '以上概念均不适用', '与题意相反的结论'):
        if fallback != correct and fallback not in distractors:
            distractors.append(fallback)
        if len(distractors) == 3:
            break
    return [correct] + distractors


def build():
    content_hash = hashlib.sha256((RELEASE + json.dumps(TARGETS, sort_keys=True)).encode()).hexdigest()
    created = {key: 0 for key in TARGETS}
    with transaction() as db:
        admin = one(db, "SELECT id FROM users WHERE role='admin' AND status='active' ORDER BY created_at,id LIMIT 1")
        if not admin:
            raise ValueError('需要先初始化管理员账号')
        release = one(db, 'SELECT content_hash FROM learning_bank_releases WHERE id=:i', i=RELEASE)
        if release and release['content_hash'] != content_hash:
            raise ValueError('同名题库发布内容已改变')
        if not release:
            # Keep the first, poorly distributed release as disabled history.
            # No rows are deleted and every prior derivation remains auditable.
            db.exec_driver_sql("""UPDATE learning_question_versions SET status='disabled'
                WHERE status='published' AND question_id LIKE 'balanced-20261129-%'""")
            insert(db, 'learning_bank_releases', id=RELEASE, content_hash=content_hash,
                   provenance=PROVENANCE, review_kind='derived_structure_checked_teacher_review_for_subjective',
                   created_at=now())

        counts = {row['kind']: row['n'] for row in rows(db,
            "SELECT kind,count(*) n FROM learning_question_versions WHERE status='published' GROUP BY kind")}
        for kind, target in TARGETS.items():
            if counts.get(kind, 0) > target:
                raise ValueError(f'{kind} 已超过目标数量，拒绝静默删除现有题目')

        fills = latest(db, 'fill')
        choices = latest(db, 'choice')
        all_sources = choices + fills
        choice_need = TARGETS['choice'] - counts.get('choice', 0)
        fill_need = TARGETS['fill'] - counts.get('fill', 0)
        subjective_need = TARGETS['subjective'] - counts.get('subjective', 0)

        if choice_need > len(fills) or fill_need > len(choices) or subjective_need > len(all_sources):
            raise ValueError('现有已发布题目不足以生成目标覆盖')

        for index, source in enumerate(balanced_sources(fills, choice_need), 1):
            options = choice_options(source, fills)
            created['choice'] += int(add(
                db, admin['id'], 'choice', index, source,
                f'关于“{source["skill_name"]}”，针对问题“{source["prompt"]}”，应选择哪一项？',
                options, 0, source['explanation'], 'choice_from_fill'))

        for index, source in enumerate(balanced_sources(choices, fill_need), 1):
            options = json.loads(source['options'])
            correct = options[int(source['answer'])].strip()
            created['fill'] += int(add(
                db, admin['id'], 'fill', index, source,
                f'{source["prompt"]}（请填写正确选项的完整内容，不要只填写序号。）',
                [correct], 0, source['explanation'], 'fill_from_choice'))

        for index, source in enumerate(balanced_sources(all_sources, subjective_need), 1):
            options = json.loads(source['options'])
            correct = options[int(source['answer'])].strip() if source['kind'] == 'choice' else options[0].strip()
            rubric = [
                f'结论准确，明确写出或等价表达“{correct}”',
                f'依据完整，说明“{source["explanation"]}”所体现的核心原理',
                '表达有条理，并能联系题干条件说明结论适用范围',
            ]
            created['subjective'] += int(add(
                db, admin['id'], 'subjective', index, source,
                f'围绕“{source["skill_name"]}”分析下列问题，给出结论并说明理由：{source["prompt"]}',
                rubric, 0, '评分参考：' + '；'.join(rubric),
                'subjective_from_reviewed_question'))

        final = {row['kind']: row['n'] for row in rows(db,
            "SELECT kind,count(*) n FROM learning_question_versions WHERE status='published' GROUP BY kind")}
        if any(final.get(kind, 0) != target for kind, target in TARGETS.items()):
            raise ValueError('题库最终数量与目标不一致，事务已回滚')
        audit(db, admin['id'], 'balanced_question_bank_imported', RELEASE,
              dump({'created': created, 'final': final, 'subjective_human_review_required': True}))
    return {'release': RELEASE, 'created': created, 'final': final}


if __name__ == '__main__':
    print(json.dumps(build(), ensure_ascii=False, indent=2))
