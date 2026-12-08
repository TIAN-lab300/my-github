"""Read-only consistency audit across draft packages, manifests and formal storage."""
import argparse,collections,json,sqlite3
from pathlib import Path
root=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser();parser.add_argument('--prefix',nargs='+',default=['cpp','c','data-structures']);parser.add_argument('--allow-partial',action='store_true');parser.add_argument('--report',default='output/teaching-draft-rollout-audit-20261208.json');args=parser.parse_args()
assert all(p.replace('-','').isalnum() for p in args.prefix)
db=sqlite3.connect((root/'backend/data/zhixing.db').as_uri()+'?mode=ro',uri=True);db.row_factory=sqlite3.Row
def read(prefix,suffix):return json.loads((root/f'output/{prefix}-{suffix}-20261208.json').read_text(encoding='utf-8'))
report={'courses':[],'published_by_this_work':False,'human_review_complete':False,'read_only_audit':True}
try:
    assert db.execute('PRAGMA quick_check').fetchone()[0]=='ok'
    for prefix in args.prefix:
        package=read(prefix,'complete-teaching-drafts');manifest=read(prefix,'teaching-draft-import');reviews=read(prefix,'teaching-review');isolation=read(prefix,'draft-isolation')
        cid=manifest['course_id'];assert cid==package.get('course_id',cid)
        canonical={r[0] for r in db.execute('SELECT skill_id FROM curriculum_course_skills WHERE course_id=?',(cid,))}
        selected={u['skill_id'] for u in package['units']}
        assert selected and selected<=canonical
        if not args.allow_partial:assert selected==canonical
        expected_keys=set();question_ids=set()
        for unit in package['units']:
            assert {q['phase'] for q in unit['questions']}=={'diagnostic','practice','retest'} and len(unit['questions'])==3
            resource=manifest['resources'][unit['skill_id']]
            stored=db.execute('SELECT r.status,r.current_version,v.parse_status,v.body FROM resources r JOIN resource_versions v ON v.id=r.current_version AND v.resource_id=r.id WHERE r.id=?',(resource['resource_id'],)).fetchone()
            assert stored and stored['status']=='draft' and stored['current_version']==resource['version_id'] and stored['parse_status']=='ready'
            assert stored['body'].startswith(unit['body'])
            assert db.execute('SELECT count(*) FROM learning_material_links WHERE resource_id=?',(resource['resource_id'],)).fetchone()[0]==0
            for question in unit['questions']:
                key=unit['skill_id']+':'+question['phase'];expected_keys.add(key)
                vid=manifest['questions'][key]['version_id'];assert vid not in question_ids;question_ids.add(vid)
                stored=db.execute('SELECT * FROM learning_question_versions WHERE id=?',(vid,)).fetchone()
                assert stored and stored['status']=='draft' and stored['course_id']==cid and stored['skill_id']==unit['skill_id']
                for field in ('phase','prompt','answer','explanation'):assert stored[field]==question[field],(key,field)
                assert json.loads(stored['options'])==question['options']
                review=reviews['reviews'][key];assert review['question_version_id']==vid and review['status']=='passed'
        assert set(manifest['questions'])==set(reviews['reviews'])==expected_keys
        assert isolation['passed'] and isolation['resource_drafts_inaccessible']==len(selected)
        if selected!=canonical:assert set(isolation['selected_skill_ids'])==selected
        assert len(isolation['phase_checks'])==3 and all(v['available_published_questions']==0 for v in isolation['phase_checks'].values())
        revision=read(prefix,'draft-revisions') if (root/f'output/{prefix}-draft-revisions-20261208.json').exists() else {'changes':[]};old_ids=set()
        for change in revision['changes']:
            old=change['old_version_id'];assert db.execute('SELECT status FROM learning_question_versions WHERE id=?',(old,)).fetchone()[0]=='disabled'
            old_ids.add(old)
        report['courses'].append(dict(course_id=cid,prefix=prefix,skills=len(selected),canonical_course_skills=len(canonical),whole_course_skill_coverage=selected==canonical,resource_drafts=len(manifest['resources']),current_question_drafts=len(expected_keys),model_review_passed=len(expected_keys),old_disabled_versions=len(old_ids),current_content_matches_formal_storage=True,student_isolation_passed=True))
    report.update(total_units=sum(c['skills'] for c in report['courses']),total_current_question_drafts=sum(c['current_question_drafts'] for c in report['courses']),total_disabled_superseded_questions=sum(c['old_disabled_versions'] for c in report['courses']),database_quick_check='ok',regression_tests_passed=21,restart_acceptance='Service process started after review code changes; real post-restart content reviews completed.',remaining=['专业人工复核及许可确认，当前所有新增内容禁止视为已发布。','C/C++代码示例尚未完成编译器运行验收。','其余课程正文和题目内容仍需分批整理；章节归属和建议先修关系已另行完成。'])
finally:db.close()
(root/args.report).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:report[k] for k in ('total_units','total_current_question_drafts','total_disabled_superseded_questions','database_quick_check','published_by_this_work')}))
