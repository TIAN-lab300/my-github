"""Publish three source-supported study recommendations, never mandatory gates."""
import json,os,sqlite3,hashlib
from pathlib import Path
import httpx
root=Path(__file__).resolve().parents[1];path=root/'output'/os.environ.get('ZHIXING_RELATION_REPORT','cpp-recommended-prerequisites-20261208.json')
candidates_path=root/'output/course-prerequisite-candidates-20261208.json'
data=json.loads(candidates_path.read_text(encoding='utf-8'))
selected_courses=set(os.environ.get('ZHIXING_RELATION_COURSES','public-C06').split(','))
course={'candidates':[edge for c in data['courses'] if c['course_id'] in selected_courses for edge in c['candidates'] if edge.get('source_url') and edge.get('source_review_note') and edge['review_status']!='rejected_as_prerequisite']}
def state():
    db=sqlite3.connect((root/'backend/data/zhixing.db').as_uri()+'?mode=ro',uri=True)
    active=db.execute('SELECT id FROM curriculum_relation_versions WHERE active=1').fetchone()
    mandatory={t:db.execute(f"SELECT before_id,after_id,kind,reason FROM {t} WHERE version_id=? AND kind='required' ORDER BY before_id,after_id",(active[0] if active else None,)).fetchall() for t in ['curriculum_course_prerequisites','curriculum_skill_prerequisites','curriculum_chapter_prerequisites']}
    protected={t:hashlib.sha256(json.dumps(db.execute('SELECT * FROM '+t+' ORDER BY 1').fetchall(),ensure_ascii=False).encode()).hexdigest() for t in ['goals','paths','observations','learning_responses','learning_question_versions']}
    db.close();return {'mandatory':mandatory,'protected':protected}
before=state();report=json.loads(path.read_text(encoding='utf-8')) if path.exists() else {'kind':'recommended','local_official_prerequisite_claim':False,'changes':[]}
def save():path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
with httpx.Client(base_url='http://127.0.0.1:8000/api/v1',trust_env=False,timeout=30) as client:
    login=client.post('/auth/login',json={'username':'admin','password':os.environ['ZHIXING_ACCEPTANCE_PASSWORD']});login.raise_for_status()
    try:
        for edge in course['candidates']:
            assert edge['proposed_kind']=='recommended' and edge.get('source_url') and edge.get('source_review_note')
            listing=client.get('/admin/curriculum/prerequisite-maintenance',params={'level':'skill','course_id':edge['before_id'].split('-K')[0]});listing.raise_for_status()
            existing=[e for e in listing.json()['edges'] if e['before_id']==edge['before_id'] and e['after_id']==edge['after_id']]
            if existing:
                assert existing[0]['kind']=='recommended'
                edge.update(active=True,review_status='source_supported_study_recommendation',local_official_approval=False,student_unlock_effect=False)
                candidates_path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
                continue
            reason='建议学习顺序，非强制准入，非本校大纲核准：'+edge['source_review_note']+' 来源：'+edge['source_url']
            body={'level':'skill','operation':'add','before_id':edge['before_id'],'after_id':edge['after_id'],'kind':'recommended','reason':reason}
            response=client.post('/admin/curriculum/prerequisites/preview',json=body);response.raise_for_status();preview=response.json()
            response=client.post('/admin/curriculum/prerequisites/commit',json={**body,'expected_version':preview['base_version'],'preview_token':preview['preview_token']});response.raise_for_status()
            report['changes'].append({'before_name':edge['before_name'],'after_name':edge['after_name'],'version_id':response.json()['id'],'kind':'recommended','impact':preview['impact']});save()
            edge.update(active=True,review_status='source_supported_study_recommendation',local_official_approval=False,student_unlock_effect=False)
            candidates_path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    finally:client.post('/auth/logout')
after=state();report.update(mandatory_relations_unchanged=before['mandatory']==after['mandatory'],protected_learning_data_unchanged=before['protected']==after['protected']);save()
assert report['mandatory_relations_unchanged'] and report['protected_learning_data_unchanged']
print(json.dumps({'recommendations_saved':len(report['changes']),'mandatory_relations_unchanged':True,'protected_learning_data_unchanged':True}))
