"""Read-only reproduction of current question revision matching; no approvals."""
import argparse
import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path


def inspect(path):
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro',uri=True)) as db:
        db.row_factory=sqlite3.Row
        db.execute('PRAGMA query_only=ON')
        items=[]
        for row in db.execute("SELECT * FROM learning_question_versions WHERE status='published' ORDER BY id"):
            question=dict(row)
            content={k:v for k,v in question.items() if k not in ('status','reviewer_id')}
            if content.get('kind')=='choice':content.pop('kind')
            digest=hashlib.sha256(json.dumps(content,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
            revisions=db.execute("SELECT id FROM curriculum_object_revisions WHERE object_type='question_content' AND object_id=? AND content_hash=?",(question['id'],digest)).fetchall()
            event=None
            if len(revisions)==1:
                event=db.execute("""SELECT status,reviewer_id,checks FROM curriculum_validation_events
                  WHERE revision_id=? AND method='human_review' AND status IN ('passed','failed')
                  ORDER BY created_at DESC,rowid DESC LIMIT 1""",(revisions[0]['id'],)).fetchone()
            reviewer=None
            if event and event['reviewer_id']:
                reviewer=db.execute('SELECT role,status FROM users WHERE id=?',(event['reviewer_id'],)).fetchone()
            items.append({'question_ref':hashlib.sha256(question['id'].encode()).hexdigest()[:16],
                          'phase':question['phase'],'content_sha256':digest,
                          'matching_revision_count':len(revisions),
                          'latest_human_status':event['status'] if event else None,
                          'reviewer_currently_active':bool(reviewer and reviewer['status']=='active'),
                          'reviewer_role':reviewer['role'] if reviewer else None,
                          'formal_path_eligible':False})
        return {'scope':'snapshot_review_binding_only','published_count':len(items),
                'matching_revision_count':sum(i['matching_revision_count']==1 for i in items),
                'latest_human_passed_count':sum(i['latest_human_status']=='passed' for i in items),
                'items':items,'limitations':['Does not authenticate historical reviewer authority',
                    'Does not assess pedagogical correctness, answer exposure, budget or prerequisite readiness']}


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('database');args=parser.parse_args()
    print(json.dumps(inspect(args.database),ensure_ascii=False,indent=2))
