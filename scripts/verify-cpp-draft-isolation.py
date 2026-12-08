import json,os
from pathlib import Path
import httpx
root=Path(__file__).resolve().parents[1];manifest=json.loads((root/os.environ.get('ZHIXING_TEACHING_MANIFEST','output/cpp-teaching-draft-import-20261208.json')).read_text(encoding='utf-8'))
course_id=manifest['course_id'];selected=set(manifest['resources']);expected=len(selected)
with httpx.Client(base_url='http://127.0.0.1:8000/api/v1',trust_env=False,timeout=30) as client:
    response=client.post('/auth/login',json={'username':'student15','password':os.environ['ZHIXING_ACCEPTANCE_PASSWORD']});response.raise_for_status()
    try:
        blocked=0
        for item in manifest['resources'].values():
            response=client.get('/resources/'+item['resource_id'])
            assert response.status_code in (403,404)
            blocked+=1
        phases={}
        for phase in ('diagnostic','practice','retest'):
            response=client.get('/learning/courses/'+course_id+'/assessment-readiness',params={'phase':phase});response.raise_for_status()
            counts=[s['available_count'] for s in response.json()['skills'] if s['id'] in selected]
            assert len(counts)==expected and sum(counts)==0
            phases[phase]={'skills':expected,'available_published_questions':0}
    finally:client.post('/auth/logout')
report={'course_id':course_id,'scope':'imported_manifest_skills_only','selected_skill_ids':sorted(selected),'student_account':'student15','resource_drafts_inaccessible':blocked,'phase_checks':phases,'passed':True,'published':False,'learning_data_modified':False}
(root/os.environ.get('ZHIXING_TEACHING_ISOLATION_REPORT','output/cpp-draft-isolation-20261208.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'blocked_draft_resources':blocked,'phase_checks':3,'passed':True}))
