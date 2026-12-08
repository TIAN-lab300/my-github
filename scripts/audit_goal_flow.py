"""Read-only flow inventory using production graph selection, not name matching."""
import argparse,hashlib,json,os,sqlite3,sys
from pathlib import Path


def inspect(path):
    path=Path(path).resolve();os.environ['ZHIXING_DATA']=str(path.parent)
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
    from sqlalchemy import create_engine,text
    from app.services.planning_rules import graph_snapshot
    from fastapi import HTTPException
    engine=create_engine('sqlite://',creator=lambda:sqlite3.connect(path.as_uri()+'?mode=ro',uri=True))
    result=[]
    try:
        with engine.connect() as db:
            db.exec_driver_sql('PRAGMA query_only=ON')
            for goal in db.execute(text("SELECT * FROM goals WHERE status='active'")).mappings():
                params={'g':goal['id']}
                engineering=db.execute(text('SELECT 1 FROM project_goal_contexts WHERE goal_id=:g'),params).first()
                binding=db.execute(text('SELECT graph_version,mappings FROM course_goal_bindings WHERE goal_id=:g'),params).mappings().first()
                row={'goal_ref':hashlib.sha256(goal['id'].encode()).hexdigest()[:16],
                     'flow':'engineering' if engineering else ('course' if binding else 'ordinary'),
                     'course_binding_present':bool(binding),'formal_path_eligible':False,'blockers':[]}
                try:
                    graph,version=graph_snapshot(db,goal['id']);nodes={n['id']:n for n in graph}
                    scope=set(json.loads(goal['skills']))
                    if not scope:row['blockers'].append('empty_goal_scope')
                    if scope-set(nodes):row['blockers'].append('goal_skill_not_in_selected_graph')
                    pending=list(scope&set(nodes))
                    while pending:
                        for prior in nodes[pending.pop()]['prerequisites']:
                            if prior not in nodes:row['blockers'].append('prerequisite_node_missing')
                            elif prior not in scope:scope.add(prior);pending.append(prior)
                    row['selected_graph_scope_count']=len(scope)
                    if binding:
                        _,active_version=graph_snapshot(db)
                        if binding['graph_version']!=active_version:row['blockers'].append('course_binding_graph_changed')
                    diagnoses=db.execute(text('''SELECT d.id FROM diagnoses d JOIN attempts a ON a.id=d.attempt_id
                        WHERE d.goal_id=:g AND d.goal_version=:v AND d.student_id=:u AND a.student_id=:u
                        AND a.goal_id=:g AND a.status='scored' '''),{**params,'v':goal['version'],'u':goal['student_id']}).all()
                    row['current_version_scored_diagnoses']=len(diagnoses)
                    if not diagnoses:row['blockers'].append('current_diagnosis_missing')
                except (HTTPException,ValueError,KeyError,TypeError):row['blockers'].append('unresolved_graph_or_scope')
                row['blockers'].append('curriculum_snapshot_and_evidence_freshness_unverified')
                result.append(row)
        return {'scope':'readonly_production_flow_inventory','goals':result}
    finally:engine.dispose()


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('database');args=parser.parse_args()
    print(json.dumps(inspect(args.database),ensure_ascii=False,indent=2))
