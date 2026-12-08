"""Stage six additional reviewed-source questions for Python builtins."""
import json
from app.core.db import transaction, one, insert, now, dump, audit
from app.services.curriculum_governance import check_question
from link_python_builtins import COURSE, SKILL, RESOURCE, VERSION, HASH

SOURCE_URL = 'https://docs.python.org/zh-cn/3.14/builtins/functions.html'
QUESTIONS = [
    ('diagnostic', 'bool-empty', '执行 bool("") 的结果是什么？',
     ['False', 'True', '空字符串', '报错'], 0,
     '空字符串在布尔值检测中为假，所以 bool("") 返回 False。', 'bool() 条目'),
    ('diagnostic', 'sum-list', '执行 sum([2, 3, 4]) 的结果是什么？',
     ['9', '234', '4', '3'], 0,
     'sum() 对可迭代对象中的数字求和，2 + 3 + 4 等于 9。', 'sum() 条目'),
    ('practice', 'sorted-list', '需要得到 [3, 1, 2] 从小到大排列的新列表，应使用哪个内置函数？',
     ['sorted()', 'reversed()', 'enumerate()', 'len()'], 0,
     'sorted() 返回按顺序排列的新列表；默认按升序排序。', 'sorted() 条目'),
    ('practice', 'any-list', '执行 any([False, 0, 5]) 的结果是什么？',
     ['True', 'False', '5', '报错'], 0,
     'any() 在可迭代对象中只要有一个元素为真就返回 True；5 为真。', 'any() 条目'),
    ('retest', 'min-list', '执行 min([8, 3, 5]) 的结果是什么？',
     ['3', '8', '5', '16'], 0,
     'min() 返回可迭代对象中的最小项，即 3。', 'min() 条目'),
    ('retest', 'zip-list', '执行 list(zip([1, 2], ["甲", "乙"])) 的结果是什么？',
     ['[(1, "甲"), (2, "乙")]', '[(1, 2), ("甲", "乙")]', '[1, "甲", 2, "乙"]', '[(1, "乙"), (2, "甲")]'], 0,
     'zip() 按位置把多个可迭代对象的元素组成元组，list() 将其转为列表。', 'zip() 条目'),
]


def apply():
    with transaction() as db:
        source = one(db, '''SELECT r.status,r.scope,r.current_version,v.hash,v.review_status
            FROM resources r JOIN resource_versions v ON v.id=r.current_version WHERE r.id=:r''', r=RESOURCE)
        if not source or source['status'] != 'published' or source['scope'] != 'school' or source['current_version'] != VERSION or source['hash'] != HASH or source['review_status'] != 'approved':
            raise ValueError('Reviewed source changed')
        if not one(db, 'SELECT 1 FROM curriculum_course_skills WHERE course_id=:c AND skill_id=:s', c=COURSE, s=SKILL):
            raise ValueError('Course skill link missing')
        admin = one(db, "SELECT id FROM users WHERE role='admin' AND status='active' ORDER BY created_at,id LIMIT 1")
        if not admin:
            raise ValueError('Active administrator required')
        output = []
        for phase, tag, prompt, options, answer, explanation, locator in QUESTIONS:
            qid = 'python-builtins-20261201-' + phase + '-' + tag
            vid = qid + '-v1'
            existing = one(db, 'SELECT id,status,prompt FROM learning_question_versions WHERE id=:i', i=vid)
            if existing:
                if existing['status'] not in ('draft', 'published') or existing['prompt'] != prompt:
                    raise ValueError('Question identity changed: ' + vid)
                output.append(vid)
                continue
            insert(db, 'learning_questions', id=qid, course_id=COURSE, owner_id=admin['id'], created_at=now())
            insert(db, 'learning_question_versions', id=vid, question_id=qid, course_id=COURSE, skill_id=SKILL,
                version=1, phase=phase, kind='choice', prompt=prompt, options=dump(options), answer=answer,
                explanation=explanation, source=dump({'kind':'public_reference', 'title':'Python 3.14 官方文档：内置函数',
                    'url':SOURCE_URL, 'review':'question_draft'}), status='draft', created_at=now())
            insert(db, 'question_source_citations', question_version_id=vid, resource_version_id=VERSION,
                source_url=SOURCE_URL, locator=locator, excerpt_hash=HASH, created_at=now())
            if check_question(db, vid)['status'] != 'passed':
                raise ValueError('Question structure invalid: ' + vid)
            audit(db, admin['id'], 'learning_question_drafted', vid)
            output.append(vid)
    return {'course_id': COURSE, 'skill_id': SKILL, 'draft_question_versions': output}


if __name__ == '__main__':
    print(json.dumps(apply(), ensure_ascii=False))
