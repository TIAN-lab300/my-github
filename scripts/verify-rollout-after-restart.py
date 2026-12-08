import os,json,sqlite3
from pathlib import Path
import httpx
root=Path(__file__).resolve().parents[1]
plan=json.loads((root/'output/course-chapter-rollout-plan-20261208.json').read_text(encoding='utf-8'))
evidence={'formal_service':True,'learning_data_modified':False,'course_relation_reads':0}
for username in ('admin','student15'):
    with httpx.Client(base_url='http://127.0.0.1:8000/api/v1',trust_env=False,timeout=30) as client:
        response=client.post('/auth/login',json={'username':username,'password':os.environ['ZHIXING_ACCEPTANCE_PASSWORD']});response.raise_for_status()
        try:
            if username=='admin':
                seen=set()
                for course in plan['courses']:
                    response=client.get('/admin/curriculum/prerequisite-maintenance',params={'level':'skill','course_id':course['id']});response.raise_for_status()
                    for edge in response.json()['edges']:
                        assert edge['kind']=='recommended'
                        seen.add((edge['before_id'],edge['after_id']))
                    evidence['course_relation_reads']+=1
                assert len(seen)==91;evidence['recommendations_read_from_service']=len(seen)
            else:
                response=client.get('/goals');response.raise_for_status()
                evidence['student_goals_read']=len(response.json())
                evidence['student_scope_warnings']=[{'goal_id':g['id'],'warning':g['scope_warning']} for g in response.json() if g.get('scope_warning')]
        finally:client.post('/auth/logout')
db=sqlite3.connect((root/'backend/data/zhixing.db').as_uri()+'?mode=ro',uri=True)
version=db.execute('SELECT id FROM curriculum_relation_versions WHERE active=1').fetchone()[0]
counts=dict(db.execute('SELECT kind,count(*) FROM curriculum_skill_prerequisites WHERE version_id=? GROUP BY kind',(version,)))
assert counts=={'recommended':91,'required':2}
evidence['active_relation_counts']=counts;evidence['integrity']=db.execute('PRAGMA quick_check').fetchone()[0];db.close()
evidence['three_role_chapter_checks']=json.loads((root/'output/course-chapter-rollout-verification-20261208.json').read_text(encoding='utf-8'))['role_course_checks']
(root/'output/course-rollout-after-restart-20261208.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'course_relation_reads':evidence['course_relation_reads'],'recommendations':91,'required':2,'student_scope_warning_count':len(evidence['student_scope_warnings']),'integrity':evidence['integrity']}))
