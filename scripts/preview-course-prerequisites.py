"""Run all candidate impact previews without committing curriculum changes."""
import os,json,sqlite3
from pathlib import Path
import httpx
root=Path(__file__).resolve().parents[1]
candidates=json.loads((root/'output/course-prerequisite-candidates-20261208.json').read_text(encoding='utf-8'))
register=json.loads((root/'output/course-prerequisite-source-register-20261208.json').read_text(encoding='utf-8'))
sources={r['course_id']:r for r in register['records']}
def state():
    db=sqlite3.connect((root/'backend/data/zhixing.db').as_uri()+'?mode=ro',uri=True)
    result=db.execute('SELECT id,active,payload_hash FROM curriculum_relation_versions ORDER BY id').fetchall();db.close();return result
before=state();results=[]
with httpx.Client(base_url='http://127.0.0.1:8000/api/v1',trust_env=False,timeout=30) as client:
    response=client.post('/auth/login',json={'username':'admin','password':os.environ['ZHIXING_ACCEPTANCE_PASSWORD']});response.raise_for_status()
    try:
        for course in candidates['courses']:
            for edge in course['candidates']:
                if edge['review_status']=='rejected_as_prerequisite':continue
                reason='候选学习建议，尚待教学核准；不作强制先修。背景参考：'+sources[course['course_id']]['source_url']
                response=client.post('/admin/curriculum/prerequisites/preview',json={'level':'skill','operation':'add','before_id':edge['before_id'],'after_id':edge['after_id'],'kind':'recommended','reason':reason})
                result={'course_id':course['course_id'],'before_id':edge['before_id'],'after_id':edge['after_id'],'http_status':response.status_code}
                if response.status_code==200:
                    preview=response.json();result.update(impact=preview['impact'],warnings=preview['warnings'],before_name=preview['before_name'],after_name=preview['after_name'])
                else:result['error']=response.json()
                results.append(result)
    finally:client.post('/auth/logout')
unchanged=before==state()
report={'previews':results,'preview_count':len(results),'passed':sum(r['http_status']==200 for r in results),
        'commits_executed':0,'relation_versions_unchanged':unchanged,
        'scope':'单条候选分别对当前正式图预览，不等于108条同时激活后的联合影响评估',
        'warning':'预览通过仅说明结构及影响估算可计算，不代表教学依据核准。'}
(root/'output/course-prerequisite-previews-20261208.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
assert unchanged
print(json.dumps({k:report[k] for k in ('preview_count','passed','commits_executed','relation_versions_unchanged')}))
