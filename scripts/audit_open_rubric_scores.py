"""Read-only aggregate audit for rubric-bound grades. No accounts or answers emitted."""
import argparse,json,sqlite3
from pathlib import Path
from contextlib import closing

def inspect(path):
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro',uri=True)) as db:
        db.execute('PRAGMA query_only=ON')
        tables={row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        required={'task_open_rubric_bindings','open_rubric_versions','open_rubric_reviews','open_rubric_grades'}
        absent=sorted(required-tables)
        if absent:return {'status':'schema_not_ready','missing_tables':absent,'read_only':True}
        result={'read_only':True,'integrity':db.execute('PRAGMA integrity_check').fetchone()[0]}
        scoped=' FROM attempts a JOIN assignments s ON s.id=a.assignment_id JOIN task_open_rubric_bindings b ON b.task_id=s.task_id '
        result['bound_tasks']=db.execute('SELECT count(*) FROM task_open_rubric_bindings').fetchone()[0]
        result['bound_attempts']=db.execute('SELECT count(*)'+scoped).fetchone()[0]
        result['cached_scores']=db.execute('SELECT count(*)'+scoped+'WHERE a.score IS NOT NULL').fetchone()[0]
        result['legacy_grade_rows']=db.execute('SELECT count(*) FROM grades g WHERE g.attempt_id IN (SELECT a.id'+scoped+')').fetchone()[0]
        result['mastery_observations']=db.execute('SELECT count(*) FROM observations o WHERE o.attempt_id IN (SELECT a.id'+scoped+')').fetchone()[0]
        result['rubric_grade_rows']=db.execute('SELECT count(*) FROM open_rubric_grades').fetchone()[0]
        malformed=0
        for (raw,) in db.execute('SELECT result FROM open_rubric_grades'):
            try:
                payload=json.loads(raw)
                if payload.get('mastery_updated') is not False:malformed+=1
            except (ValueError,TypeError,AttributeError):malformed+=1
        result['unexpected_evidence_flags']=malformed
        result['status']='needs_review' if any(result[k] for k in ('cached_scores','legacy_grade_rows','mastery_observations','unexpected_evidence_flags')) or result['integrity']!='ok' else 'no_conflicts_detected'
        result['publication_approved']=False
        return result

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('database');parser.add_argument('--output',required=True);args=parser.parse_args()
    output=Path(args.output)
    if output.exists():raise SystemExit('Output exists; choose a new report filename')
    result=inspect(args.database);output.parent.mkdir(parents=True,exist_ok=True);output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False))
