"""Read-only engineering graph scope and canonical mastery inventory."""
import argparse
import hashlib
import json
import os
import sqlite3
import sys
from pathlib import Path


def ref(value):return hashlib.sha256(value.encode()).hexdigest()[:16]


def inspect(path):
    path=Path(path).resolve();os.environ['ZHIXING_DATA']=str(path.parent)
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
    from sqlalchemy import create_engine,text
    from app.services.learning import mastery
    engine=create_engine('sqlite://',creator=lambda:sqlite3.connect(path.as_uri()+'?mode=ro',uri=True))
    output=[]
    try:
        with engine.connect() as db:
            db.exec_driver_sql('PRAGMA query_only=ON')
            for goal in db.execute(text("SELECT id,student_id FROM goals WHERE status='active'")).mappings():
                item={'goal_ref':ref(goal['id']),'formal_path_eligible':False,'blockers':[],'skills':[]}
                ctx=db.execute(text('SELECT graph_version,skill_ids FROM project_goal_contexts WHERE goal_id=:g'),{'g':goal['id']}).mappings().first()
                if not ctx:
                    item['blockers'].append('engineering_context_missing');output.append(item);continue
                graph=db.execute(text('SELECT nodes FROM graph_versions WHERE id=:g'),{'g':ctx['graph_version']}).first()
                if not graph:
                    item['blockers'].append('graph_missing');output.append(item);continue
                nodes=json.loads(graph[0]);by_id={n['id']:n for n in nodes}
                native={}
                for n in nodes:
                    if n.get('native_skill_id'):native.setdefault(n['native_skill_id'],[]).append(n['id'])
                targets=json.loads(ctx['skill_ids']);selected=set()
                if not isinstance(targets,list) or not targets:
                    item['blockers'].append('target_scope_empty_or_invalid');output.append(item);continue
                for sid in targets:
                    matches=native.get(sid,[])
                    if len(matches)!=1:item['blockers'].append('target_mapping_missing_or_ambiguous')
                    else:selected.add(matches[0])
                pending=list(selected)
                while pending:
                    node=by_id[pending.pop()]
                    for prior in node['prerequisites']:
                        if prior not in by_id:item['blockers'].append('prerequisite_node_missing')
                        elif prior not in selected:selected.add(prior);pending.append(prior)
                evidence=mastery(db,goal['student_id'])
                for identity in sorted(selected):
                    node=by_id[identity];sid=node.get('native_skill_id')
                    observed=evidence.get(sid) if sid else None
                    if not sid:item['blockers'].append('canonical_skill_missing')
                    item['skills'].append({'skill_ref':ref(sid or identity),'target':sid in targets,
                        'evidence_count':observed['evidence_count'] if observed else 0,
                        'probability':observed['probability'] if observed else None,
                        'evidence_attempt_present':bool(observed and observed.get('last_update',{}).get('evidence_id'))})
                item['blockers'].append('evidence_freshness_and_goal_revision_not_yet_verified')
                item['blockers']=sorted(set(item['blockers']));output.append(item)
        return {'scope':'readonly_frozen_graph_inventory','goals':output}
    finally:engine.dispose()


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('database');args=parser.parse_args()
    print(json.dumps(inspect(args.database),ensure_ascii=False,indent=2))
