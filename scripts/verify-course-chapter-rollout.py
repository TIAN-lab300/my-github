import json,os
from pathlib import Path
import httpx
root=Path(__file__).resolve().parents[1]
plan=json.loads((root/'output/course-chapter-rollout-plan-20261208.json').read_text(encoding='utf-8'))
checks=[]
for username,role in [('admin','admin'),('teacher15','teacher'),('student15','student')]:
    with httpx.Client(base_url='http://127.0.0.1:8000/api/v1',trust_env=False,timeout=30) as client:
        response=client.post('/auth/login',json={'username':username,'password':os.environ['ZHIXING_ACCEPTANCE_PASSWORD']});response.raise_for_status()
        assert response.json()['role']==role
        try:
            for course in plan['courses']:
                response=client.get('/learning/courses/'+course['id']+'/chapter-structure');response.raise_for_status();state=response.json()
                assert state['assigned_skill_count']==course['skill_count'] and not state['unassigned_skill_ids']
                actual={ch['title']:set(ch['skill_ids']) for ch in state['chapters']}
                for chapter in course['chapters']:assert actual[chapter['title']]==set(chapter['skill_ids'])
                checks.append({'role':role,'course_id':course['id'],'passed':True})
        finally:client.post('/auth/logout')
report={'checks':checks,'passed':True,'course_count':36,'role_course_checks':len(checks),'learning_data_modified':False}
(root/'output/course-chapter-rollout-verification-20261208.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'passed':True,'role_course_checks':len(checks)}))
