"""Separate structural validity, source relevance and teaching approval."""
import json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
path=root/'output/course-prerequisite-candidates-20261208.json'
data=json.loads(path.read_text(encoding='utf-8'))
plan=json.loads((root/'output/course-chapter-rollout-plan-20261208.json').read_text(encoding='utf-8'))
allowed={c['id']:{s for chapter in c['chapters'] for s in chapter['skill_ids']} for c in plan['courses']}
checked=[];rejected=[]
cpp_sources={
 ('public-C06-K003','public-C06-K004'):('https://isocpp.github.io/CppCoreGuidelines/CppCoreGuidelines#Rc-ctor','C.40/C.41 将构造函数与类不变量、对象初始化联系起来；支持先理解类与对象再学习构造过程的建议。'),
 ('public-C06-K007','public-C06-K008'):('https://isocpp.github.io/CppCoreGuidelines/CppCoreGuidelines#Rh-domain','C.120—C.128 涉及类层次、接口与虚函数；支持先理解继承再学习运行时多态的建议。'),
 ('public-C06-K004','public-C06-K012'):('https://isocpp.github.io/CppCoreGuidelines/CppCoreGuidelines#Rr-raii','R.1 以构造/析构配对说明资源自动管理；支持先理解生命周期再学习 RAII 的建议。')}
for course in data['courses']:
    nodes=allowed[course['course_id']];edges=[]
    for edge in course['candidates']:
        before,after=edge['before_id'],edge['after_id']
        assert before in nodes and after in nodes and before!=after
        assert edge['active'] is False and edge['student_unlock_effect'] is False
        if (before,after)==('public-C01-K004','public-C01-K005'):
            edge['review_status']='rejected_as_prerequisite'
            edge['review_note']='分支与循环属于不同控制结构，目录先后不足以证明先修依赖；不进入先修提交队列。'
            rejected.append({'course_id':course['course_id'],'before_id':before,'after_id':after,'reason':edge['review_note']})
            continue
        if (before,after) in cpp_sources:
            url,note=cpp_sources[(before,after)]
            edge.update(source_url=url,source_review_note=note,review_status='source_relevant_pending_teaching_approval',
                        source_scope='技术原理支持学习建议，不是本校官方先修要求',checked_at='2026-12-08')
        edges.append((before,after))
    assert len(set(edges))==len(edges)
    remaining=set(nodes);done=set()
    while remaining:
        ready={n for n in remaining if all(a in done for a,b in edges if b==n)}
        assert ready,'Candidate cycle: '+course['course_id']
        done|=ready;remaining-=ready
    checked.append({'course_id':course['course_id'],'structural_validation':'passed','eligible_candidate_count':len(edges)})
path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
report={'courses_structurally_checked':len(checked),'checks':checked,'rejected':rejected,
        'source_relevant_cpp_suggestions':3,'formal_changes':False,'teaching_approval_complete':False}
(root/'output/course-prerequisite-candidate-review-20261208.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'courses_checked':len(checked),'rejected_candidates':len(rejected),'remaining_candidates':sum(c['eligible_candidate_count'] for c in checked),'source_relevant_suggestions':3}))
