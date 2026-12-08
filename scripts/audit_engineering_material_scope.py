"""Exact engineering scope inventory on a private snapshot. No path creation."""
import argparse,hashlib,json,sqlite3
from contextlib import closing
from pathlib import Path
from audit_exposure_history import inspect as exposure_history,keys
from audit_question_review_bindings import inspect as review_bindings


def ref(value):return hashlib.sha256(value.encode()).hexdigest()[:16]


def inspect(path):
    path=Path(path).resolve()
    binding={q['question_ref']:q for q in review_bindings(path)['items']}
    result=[]
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as db:
        db.row_factory=sqlite3.Row;db.execute('PRAGMA query_only=ON')
        for g in db.execute("SELECT * FROM goals WHERE status='active'"):
            ctx=db.execute('SELECT * FROM project_goal_contexts WHERE goal_id=?',(g['id'],)).fetchone()
            if not ctx:continue
            graph=db.execute('SELECT nodes FROM graph_versions WHERE id=?',(ctx['graph_version'],)).fetchone()
            row={'goal_ref':ref(g['id']),'formal_path_eligible':False,'skills':[],'blockers':[]}
            if not graph:row['blockers'].append('frozen_graph_missing');result.append(row);continue
            nodes={n['id']:n for n in json.loads(graph[0])};scope=set(json.loads(g['skills']))
            pending=list(scope)
            while pending:
                node=nodes.get(pending.pop())
                if not node:row['blockers'].append('graph_mapping_missing');continue
                for prior in node['prerequisites']:
                    if prior not in scope:scope.add(prior);pending.append(prior)
            history=exposure_history(path,g['student_id'],include_identities=True)
            if history['history_status']=='blocked':row['blockers'].append('history_incomplete')
            seen=set(history['merged_identities'])
            for identity in sorted(scope):
                node=nodes.get(identity);native=node.get('native_skill_id') if node else None
                if not native:row['blockers'].append('canonical_skill_missing');continue
                skill=db.execute('SELECT course_id FROM curriculum_catalog_skills WHERE id=?',(native,)).fetchone()
                if not skill:row['blockers'].append('catalog_skill_missing');continue
                counts={p:0 for p in ('diagnostic','practice','retest')}
                excluded={'published_rows':0,'superseded':0,'human_review_unverified':0,'already_exposed':0}
                for q in db.execute("SELECT * FROM learning_question_versions WHERE skill_id=? AND course_id=? AND status='published'",(native,skill[0])):
                    excluded['published_rows']+=1
                    newest=db.execute("SELECT 1 FROM learning_question_versions WHERE question_id=? AND version>? AND status!='draft' LIMIT 1",(q['question_id'],q['version'])).fetchone()
                    audit=binding.get(ref(q['id']))
                    if newest:excluded['superseded']+=1;continue
                    if not audit or audit['latest_human_status']!='passed' or not audit['reviewer_currently_active'] or audit['reviewer_role'] not in ('teacher','admin'):
                        excluded['human_review_unverified']+=1;continue
                    if any(k in seen for k in keys(dict(q))):excluded['already_exposed']+=1;continue
                    counts[q['phase']]+=1
                material_count=db.execute('''SELECT count(*) FROM learning_material_links m JOIN resources r ON r.id=m.resource_id
                  JOIN resource_versions v ON v.id=m.resource_version_id AND v.resource_id=r.id
                  WHERE m.skill_id=? AND r.status='published' AND r.current_version=v.id AND v.parse_status='ready'
                  AND length(trim(v.body))>0 AND (r.scope='school' OR (r.scope='private' AND r.owner_id=?)
                  OR (r.scope='class' AND r.class_id=?))''',(native,g['student_id'],g['class_id'])).fetchone()[0]
                row['skills'].append({'skill_ref':ref(native),'unexposed_human_reviewed_question_counts':counts,
                                      'question_filter_counts':excluded,
                                      'linked_material_count':db.execute('SELECT count(*) FROM learning_material_links WHERE skill_id=?',(native,)).fetchone()[0],
                                      'current_text_material_count':material_count})
                if not all(counts.values()):row['blockers'].append('reviewed_unexposed_phase_missing')
                if not material_count:row['blockers'].append('current_readable_text_material_missing')
            row['blockers']+=['full_workload_and_prerequisite_policy_unverified','formal_candidate_api_not_implemented']
            row['blockers']=sorted(set(row['blockers']));result.append(row)
    return {'scope':'engineering_readonly_inventory_not_authorization','goals':result}


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('database');args=parser.parse_args()
    print(json.dumps(inspect(args.database),ensure_ascii=False,indent=2))
