"""Read-only state inventory, never infers production eligibility."""
import argparse
import hashlib
import json
import sqlite3
from pathlib import Path


def inspect(path):
    path=Path(path).resolve()
    with sqlite3.connect(path.as_uri()+'?mode=ro',uri=True) as db:
        db.execute('PRAGMA query_only=ON')
        result=[]
        for ident,student,version in db.execute("SELECT id,student_id,version FROM goals WHERE status='active'"):
            current=db.execute('''SELECT count(*) FROM diagnoses d JOIN attempts a ON a.id=d.attempt_id
              WHERE d.goal_id=? AND d.student_id=? AND d.goal_version=? AND a.student_id=?
              AND a.goal_id=? AND a.status='scored' ''',(ident,student,version,student,ident)).fetchone()[0]
            budget=db.execute('SELECT version,timezone FROM budgets WHERE user_id=?',(student,)).fetchone()
            reservations=db.execute("SELECT count(*) FROM reservations WHERE student_id=? AND status='active'",(student,)).fetchone()[0]
            context=db.execute('SELECT graph_version,relation_version FROM project_goal_contexts WHERE goal_id=?',(ident,)).fetchone()
            result.append({'goal_ref':hashlib.sha256(ident.encode()).hexdigest()[:16],
                           'goal_version':version,'current_scored_diagnosis_count':current,
                           'budget_record_present':budget is not None,
                           'active_student_reservation_count':reservations,
                           'engineering_graph_context_present':context is not None,
                           'formal_path_eligible':False,
                           'unresolved':['immutable_material_review_adapter',
                                         'exact_curriculum_scope_and_prerequisite_evidence',
                                         'dated_budget_availability','canonical_question_exposure_identity']})
        return {'scope':'snapshot_readonly_inventory','quick_check':db.execute('PRAGMA quick_check').fetchone()[0],
                'foreign_key_errors':len(db.execute('PRAGMA foreign_key_check').fetchall()),
                'active_goal_count':len(result),'goals':result}


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('database');args=parser.parse_args()
    print(json.dumps(inspect(args.database),ensure_ascii=False,indent=2))
