"""Catalogue gaps are planning inputs, never inferred teaching prerequisites."""
import json,sqlite3
from pathlib import Path
root=Path(__file__).resolve().parents[1]
coverage=json.loads((root/'output/formal-chapter-prerequisite-readonly-20261207.json').read_text(encoding='utf-8'))
db=sqlite3.connect((root/'backend/data/zhixing.db').as_uri()+'?mode=ro',uri=True)
backlog=[]
for course in coverage['courses']:
    cid=course['id']
    ready=db.execute('''SELECT count(DISTINCT m.skill_id) FROM learning_material_links m
      JOIN resources r ON r.id=m.resource_id AND r.status='published' AND r.scope='school'
      JOIN resource_versions v ON v.id=m.resource_version_id AND v.id=r.current_version
      WHERE m.course_id=? AND v.parse_status='ready' AND length(trim(v.body))>0''',(cid,)).fetchone()[0]
    covered={phase:db.execute('''SELECT count(DISTINCT v.skill_id) FROM learning_question_versions v
      WHERE v.course_id=? AND v.phase=? AND v.status='published'
      AND NOT EXISTS(SELECT 1 FROM learning_question_versions n WHERE n.question_id=v.question_id AND n.version>v.version AND n.status='published')''',(cid,phase)).fetchone()[0] for phase in ('diagnostic','practice','retest')}
    gaps=[]
    if course['assigned_skill_count']<course['skill_count']:gaps.append('核对教学大纲并确认章节归属')
    if ready<course['skill_count']:gaps.append('补充或审核关联正文')
    if any(count<course['skill_count'] for count in covered.values()):gaps.append('补齐初测、练习及重测题并审核')
    backlog.append({**course,'skills_with_ready_school_material':ready,'skills_with_questions_by_phase':covered,
                    'rollout_gaps':gaps,'prerequisite_review':'须依据教学材料人工确认，不从目录顺序自动建立',
                    'auto_publish_allowed':False})
db.close()
report={'database_access':'read-only','courses':backlog,
        'stage_order':['确认教学大纲与正文依据','建立章节及知识点归属','人工核对先修关系','补齐三阶段题目并审核','隔离验收后正式小范围验收'],
        'directory_only_courses':sum(c['chapter_count']==0 and c['published_question_versions']==0 for c in backlog),
        'warning':'目录存在不代表课程教学内容、题库或先修依据已经齐备。'}
(root/'output/course-rollout-backlog-20261207.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'courses':len(backlog),'directory_only_courses':report['directory_only_courses'],
                  'courses_with_ready_body':sum(c['skills_with_ready_school_material']>0 for c in backlog)}))
