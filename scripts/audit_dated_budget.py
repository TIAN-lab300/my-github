"""Read-only replacement-schedule probe using the existing allocator."""
import argparse
import hashlib
import json
import os
import sqlite3
import sys
from pathlib import Path


def inspect(path,minutes=20):
    if type(minutes) is not int or not 1<=minutes<=1440:raise ValueError('Invalid probe minutes')
    path=Path(path).resolve()
    os.environ['ZHIXING_DATA']=str(path.parent)
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
    from sqlalchemy import create_engine,text
    from fastapi import HTTPException
    from app.services.learning import allocate
    engine=create_engine('sqlite://',creator=lambda:sqlite3.connect(path.as_uri()+'?mode=ro',uri=True))
    result=[]
    try:
        with engine.connect() as db:
            db.exec_driver_sql('PRAGMA query_only=ON')
            goals=db.execute(text("SELECT id,student_id,due_date,weekly_minutes FROM goals WHERE status='active'")).mappings().all()
            for goal in goals:
                item={'goal_ref':hashlib.sha256(goal['id'].encode()).hexdigest()[:16],
                      'probe_minutes':minutes,'mode':'replace_existing_goal_reservations',
                      'formal_path_eligible':False}
                try:
                    schedule=allocate(db,goal['student_id'],minutes,goal['due_date'],goal['id'],goal['weekly_minutes'])
                    item.update(status='probe_fits',schedule=schedule)
                except HTTPException as exc:
                    detail=exc.detail
                    item.update(status='blocked',http_status=exc.status_code,
                                reason=detail if isinstance(detail,(dict,str)) else 'invalid_state')
                except (ValueError,KeyError,TypeError) as exc:
                    item.update(status='blocked',reason='invalid_or_missing_budget_state',error_type=type(exc).__name__)
                result.append(item)
        return {'scope':'readonly_replacement_budget_probe_not_full_plan','items':result,
                'limitations':['20 minutes by default is a probe, not the actual required learning workload',
                    'Excluding this goal reservations is replacement-only, not permission to add a second path',
                    'No time or budget reservation is written; acceptance must revalidate current state']}
    finally:engine.dispose()


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('database');parser.add_argument('--minutes',type=int,default=20)
    args=parser.parse_args();print(json.dumps(inspect(args.database,args.minutes),ensure_ascii=False,indent=2))
