"""Explicit conceptual proposals; never activate unverified unlock requirements."""
import json,sqlite3
from pathlib import Path
root=Path(__file__).resolve().parents[1]
# Indexes refer to stable existing knowledge IDs, not inferred chapter adjacency.
pairs={1:[(4,5),(7,8),(9,11)],2:[(3,4),(6,7),(7,9)],3:[(6,7),(9,10),(10,11)],
4:[(1,3),(2,3),(5,6)],5:[(2,4),(3,5),(9,10)],6:[(3,4),(7,8),(4,12)],
7:[(1,3),(6,7),(8,9)],8:[(2,3),(2,4),(11,12)],9:[(2,4),(6,7),(6,8)],
10:[(2,3),(2,4),(6,7)],11:[(1,7),(5,6),(7,8)],12:[(4,5),(4,6),(8,9)],
13:[(2,10),(3,6),(7,9)],14:[(1,3),(2,5),(9,10)],15:[(2,3),(4,5),(7,8)],
16:[(1,4),(5,7),(8,10)],17:[(1,2),(2,3),(5,6)],18:[(1,2),(3,4),(5,6)],
19:[(2,3),(6,7),(6,8)],20:[(1,2),(5,6),(2,4)],21:[(1,2),(2,3),(3,4)],
22:[(1,2),(2,3),(3,4),(6,7)],23:[(1,2),(3,4),(7,8)],24:[(1,2),(2,3),(7,8)],
25:[(2,5),(3,4),(5,7)],26:[(1,2),(1,3),(4,7)],27:[(1,2),(5,6),(8,6)],
28:[(1,2),(2,3),(5,6)],29:[(1,2),(1,3),(4,5)],30:[(2,3),(3,6),(6,7)],
31:[(1,2),(3,4),(6,7)],32:[(1,10),(2,3),(6,7)],33:[(1,2),(3,4),(4,8)],
34:[(2,5),(3,4),(1,8)],35:[(1,2),(2,3),(6,7)],36:[(1,3),(3,4),(6,7)]}
db=sqlite3.connect((root/'backend/data/zhixing.db').as_uri()+'?mode=ro',uri=True)
courses=[]
for number,edges in pairs.items():
    cid=f'public-C{number:02}'
    course_name=db.execute('SELECT name FROM curriculum_catalog_courses WHERE id=?',(cid,)).fetchone()[0]
    names=dict(db.execute('SELECT s.id,s.name FROM curriculum_course_skills cs JOIN curriculum_catalog_skills s ON s.id=cs.skill_id WHERE cs.course_id=?',(cid,)))
    candidates=[]
    for before,after in edges:
        before_id=f'{cid}-K{before:03}';after_id=f'{cid}-K{after:03}'
        assert before_id in names and after_id in names and before_id!=after_id
        candidates.append({'before_id':before_id,'before_name':names[before_id],'after_id':after_id,'after_name':names[after_id],
                           'proposed_kind':'recommended','basis':'概念学习依赖的人工整理建议；尚未与本校教学大纲逐条核准',
                           'review_status':'pending_teaching_basis','active':False,'student_unlock_effect':False})
    courses.append({'course_id':cid,'course_name':course_name,'candidates':candidates})
db.close()
report={'courses':courses,'formal_edges_modified':False,'required_edges_created':0,
        'review_policy':'逐条核对直接教学依据后，使用管理员影响预览提交；不得从章节顺序生成强制先修。',
        'references':[{'url':'https://ocw.mit.edu/courses/6-006-introduction-to-algorithms-spring-2020/pages/syllabus/','scope':'算法课程的编程与离散数学背景参考，不是本校课程的直接先修核准'},
                      {'url':'https://www.ml.cmu.edu/academics/ml-intro-classes','scope':'机器学习数学与计算背景参考，非全部课程逐条依据'}]}
(root/'output/course-prerequisite-candidates-20261208.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'courses':len(courses),'candidate_edges':sum(len(c['candidates']) for c in courses),'formal_edges_modified':False}))
