"""Resumable content-only model review; never calls the publish endpoint."""
import os,json,argparse
from pathlib import Path
import httpx
root=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser();parser.add_argument('--limit',type=int,default=6);parser.add_argument('--retry-unavailable',action='store_true');parser.add_argument('--retry-failed',action='store_true');args=parser.parse_args()
assert 1<=args.limit<=150
manifest=json.loads((root/os.environ.get('ZHIXING_TEACHING_MANIFEST','output/cpp-teaching-draft-import-20261208.json')).read_text(encoding='utf-8'))
path=root/os.environ.get('ZHIXING_TEACHING_REVIEW_REPORT','output/cpp-teaching-review-20261208.json')
report=json.loads(path.read_text(encoding='utf-8')) if path.exists() else {'reviews':{},'publish_calls':0}
contract='teaching-content-options-array-v2'
if report.get('review_contract')!=contract:
    report.setdefault('previous_contract_reviews',[]).append({'contract':report.get('review_contract','legacy-string-options'),'reviews':report['reviews']})
    report['reviews']={};report['review_contract']=contract
def save():path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
if args.retry_unavailable:
    for key,value in list(report['reviews'].items()):
        if value['status']=='unavailable':
            report.setdefault('unavailable_attempts',[]).append({'key':key,**value})
            del report['reviews'][key]
save()
if args.retry_failed:
    for key,value in list(report['reviews'].items()):
        if value['status']=='failed':
            report.setdefault('failed_recheck_history',[]).append({'key':key,**value})
            del report['reviews'][key]
    save()
pending=[(key,item) for key,item in manifest['questions'].items() if key not in report['reviews']]
with httpx.Client(base_url='http://127.0.0.1:8000/api/v1',trust_env=False,timeout=50) as client:
    login=client.post('/auth/login',json={'username':'admin','password':os.environ['ZHIXING_ACCEPTANCE_PASSWORD']});login.raise_for_status()
    try:
        for key,item in pending[:args.limit]:
            response=client.post('/learning/questions/'+item['version_id']+'/review-content')
            if response.status_code in (401,403,404):raise RuntimeError('Review endpoint unavailable or account unauthorized; no publish attempted')
            response.raise_for_status();value=response.json()
            assert value.get('review_contract')==contract,'Service still uses old review input; restart required'
            assert value['status']=='draft' and value['published'] is False
            report['reviews'][key]={'question_version_id':item['version_id'],**value['teaching_validation']};save()
            print(key+': '+str(value['teaching_validation']['status']),flush=True)
            if value['teaching_validation']['status']=='unavailable':break
    finally:client.post('/auth/logout')
print(json.dumps({'reviewed':len(report['reviews']),'publish_calls':0}))
