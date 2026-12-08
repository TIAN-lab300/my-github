"""Read-only dependency audit using a non-writing revision resolver."""
import argparse,hashlib,json,os,sqlite3,sys
from pathlib import Path
from unittest.mock import patch


def inspect(path):
    path=Path(path).resolve();os.environ['ZHIXING_DATA']=str(path.parent)
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
    from sqlalchemy import create_engine,text
    from app.services import curriculum_governance as governance
    from app.core.db import one,dump
    def lookup(db,kind,identity,payload):
        digest=hashlib.sha256(dump(payload).encode()).hexdigest()
        row=one(db,'SELECT id FROM curriculum_object_revisions WHERE object_type=:t AND object_id=:i AND content_hash=:h',t=kind,i=identity,h=digest)
        return row['id'] if row else None
    engine=create_engine('sqlite://',creator=lambda:sqlite3.connect(path.as_uri()+'?mode=ro',uri=True))
    result=[]
    try:
        with engine.connect() as db,patch.object(governance,'revision',lookup):
            db.exec_driver_sql('PRAGMA query_only=ON')
            for goal in db.execute(text("SELECT * FROM goals WHERE status='active'")).mappings():
                row={'goal_ref':hashlib.sha256(goal['id'].encode()).hexdigest()[:16],
                     'formal_path_eligible':False,'blockers':[]}
                saved=db.execute(text('SELECT * FROM curriculum_dependency_items WHERE snapshot_id=:s'),{'s':goal['curriculum_snapshot_id']}).mappings().all()
                if not saved:row['blockers'].append('dependency_snapshot_absent')
                else:
                    skills=[i['object_id'] for i in saved if i['object_type']=='skill']
                    try:
                        current={(t,i):r for t,i,r in governance.snapshot(db,goal['id'],skills)}
                        row['changed_dependency_count']=sum(current.get((i['object_type'],i['object_id']))!=i['revision_id'] for i in saved)
                        row['unrecorded_current_revision_count']=sum(r is None for r in current.values())
                        if row['changed_dependency_count'] or row['unrecorded_current_revision_count']:row['blockers'].append('dependency_changed_or_unrecorded')
                    except Exception as exc:
                        row['blockers'].append('dependency_resolution_failed:'+type(exc).__name__)
                diagnoses=db.execute(text('''SELECT d.curriculum_snapshot_id FROM diagnoses d JOIN attempts a ON a.id=d.attempt_id
                    WHERE d.goal_id=:g AND d.goal_version=:v AND d.student_id=:u AND a.student_id=:u
                    AND a.status='scored' AND a.goal_id=:g'''),{'g':goal['id'],'v':goal['version'],'u':goal['student_id']}).all()
                row['current_diagnosis_count']=len(diagnoses)
                row['diagnosis_snapshot_matches']=sum(bool(goal['curriculum_snapshot_id']) and d[0]==goal['curriculum_snapshot_id'] for d in diagnoses)
                if row['diagnosis_snapshot_matches']!=len(diagnoses) or not diagnoses:row['blockers'].append('diagnosis_snapshot_unverified')
                result.append(row)
        return {'scope':'readonly_dependency_evidence_inventory','goals':result}
    finally:engine.dispose()


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('database');args=parser.parse_args()
    print(json.dumps(inspect(args.database),ensure_ascii=False,indent=2))
