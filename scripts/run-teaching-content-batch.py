"""Resume authored draft batches through import, review, isolation and review artifacts.

No generation, publication, relation changes or automatic retry of rejected reviews.
Credentials are inherited from the caller environment and never persisted.
"""
import argparse,collections,datetime,hashlib,json,os,sqlite3,subprocess,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser();parser.add_argument('--prefix',nargs='+',required=True);parser.add_argument('--report',default='output/teaching-content-run-20261208.json');args=parser.parse_args()
assert args.prefix and len(args.prefix)==len(set(args.prefix)) and all(p.replace('-','').isalnum() for p in args.prefix)
if not os.environ.get('ZHIXING_ACCEPTANCE_PASSWORD'):raise RuntimeError('Set ZHIXING_ACCEPTANCE_PASSWORD in caller environment; do not embed credentials in files')
packages={}
for prefix in args.prefix:
    package=json.loads((root/f'output/{prefix}-complete-teaching-drafts-20261208.json').read_text(encoding='utf-8'))
    assert package['publish_allowed'] is False and package['questions_count']==sum(len(u['questions']) for u in package['units'])
    assert len({u['skill_id'] for u in package['units']})==package['units_count']==len(package['units'])
    packages[prefix]=package
def snapshot():
    with sqlite3.connect((root/'backend/data/zhixing.db').as_uri()+'?mode=ro',uri=True) as db:
        db.execute('BEGIN')
        state={t:db.execute('SELECT * FROM '+t+' ORDER BY 1').fetchall() for t in ('goals','paths','observations','learning_responses')}
        active=db.execute('SELECT id FROM curriculum_relation_versions WHERE active=1').fetchall()
        state['active_relation_versions']=active
        for table in ('curriculum_course_prerequisites','curriculum_skill_prerequisites','curriculum_chapter_prerequisites'):
            state[table]=db.execute('SELECT before_id,after_id,kind,reason FROM '+table+' WHERE version_id IN (SELECT id FROM curriculum_relation_versions WHERE active=1) ORDER BY before_id,after_id,kind').fetchall()
        return {k:hashlib.sha256(json.dumps(v,ensure_ascii=False).encode('utf-8')).hexdigest() for k,v in state.items()}
def catalog_counts():
    with sqlite3.connect((root/'backend/data/zhixing.db').as_uri()+'?mode=ro',uri=True) as db:
        return {t:db.execute('SELECT count(*) FROM '+t).fetchone()[0] for t in ('resources','learning_question_versions','learning_material_links')}
report=dict(started_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),prefixes=args.prefix,steps=[],complete=False,publish_calls=0,human_review_complete=False)
path=root/args.report
def save():path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
before=snapshot();report['catalog_counts_before']=catalog_counts()
complete_manifests=True
for prefix,package in packages.items():
    manifest_path=root/f'output/{prefix}-teaching-draft-import-20261208.json'
    if not manifest_path.exists():complete_manifests=False;continue
    manifest=json.loads(manifest_path.read_text(encoding='utf-8'))
    complete_manifests=complete_manifests and len(manifest['resources'])==package['units_count'] and len(manifest['questions'])==package['questions_count']
report['resumed_complete_import_manifests']=complete_manifests;save()
try:
    for prefix,package in packages.items():
        env={**os.environ,'ZHIXING_TEACHING_PACKAGE':f'output/{prefix}-complete-teaching-drafts-20261208.json','ZHIXING_TEACHING_MANIFEST':f'output/{prefix}-teaching-draft-import-20261208.json','ZHIXING_TEACHING_REVIEW_REPORT':f'output/{prefix}-teaching-review-20261208.json','ZHIXING_TEACHING_ISOLATION_REPORT':f'output/{prefix}-draft-isolation-20261208.json'}
        for stage,script,options in (
            ('import','import-cpp-teaching-drafts.py',[]),
            ('review','review-cpp-draft-batch.py',['--limit','150']),
            ('student_isolation','verify-cpp-draft-isolation.py',[]),
            ('review_document','build-teaching-review-document.py',['--prefix',prefix])):
            report['current_step']={'prefix':prefix,'stage':stage};save()
            subprocess.run([sys.executable,str(root/'scripts'/script),*options],cwd=root,env=env,check=True)
            report['steps'].append({'prefix':prefix,'stage':stage,'completed':True});save()
        reviews=json.loads((root/env['ZHIXING_TEACHING_REVIEW_REPORT']).read_text(encoding='utf-8'))['reviews']
        assert len(reviews)==package['questions_count'],'Review stopped early; resume only after checking unavailable result'
        counts=dict(collections.Counter(r['status'] for r in reviews.values()))
        report.setdefault('courses',[]).append({'prefix':prefix,'course_id':package['course_id'],'units':package['units_count'],'questions':package['questions_count'],'model_review_counts':counts});save()
        if counts.get('unavailable'):raise RuntimeError('Review unavailable; results preserved, no automatic retry or publication')
    report['complete']=True
    report['all_model_reviews_passed']=all(c['model_review_counts']=={'passed':c['questions']} for c in report['courses'])
    report['completion_scope']='完成草稿流水线，不代表人工审核、正式发布或整门课程内容齐备。'
except Exception as exc:
    report['error_type']=type(exc).__name__
    raise
finally:
    after=snapshot();report['protected_state_unchanged']=before==after
    report['protected_state_hashes_before']=before;report['protected_state_hashes_after']=after
    report['catalog_counts_after']=catalog_counts()
    if complete_manifests:report['resume_created_no_duplicate_catalog_rows']=report['catalog_counts_before']==report['catalog_counts_after']
    report['finished_at']=datetime.datetime.now(datetime.timezone.utc).isoformat();save()
assert report['protected_state_unchanged'],'Protected learning data or graph changed during run; investigate concurrent operations'
if complete_manifests:assert report['resume_created_no_duplicate_catalog_rows'],'Catalogue counts changed during resume; inspect concurrency or duplicate creation'
print(json.dumps({'courses_processed':len(report.get('courses',[])),'steps_completed':len(report['steps']),'protected_state_unchanged':True,'publish_calls':0}))
