"""Read-only historical impact candidates; never invalidates a grade or observation."""
import json,re,sqlite3
from pathlib import Path
root=Path(__file__).resolve().parents[1];report={'account':'student15','read_only':True,'automatic_invalidation':False,'goals':[]}
with sqlite3.connect((root/'backend/data/zhixing.db').as_uri()+'?mode=ro',uri=True) as db:
    db.row_factory=sqlite3.Row;db.execute('BEGIN')
    uid=db.execute("SELECT id FROM users WHERE username='student15'").fetchone()['id']
    for goal in db.execute("SELECT id,title,skills FROM goals WHERE student_id=? AND title LIKE '%软件工程%'",(uid,)).fetchall():
        item={'goal_id':goal['id'],'title':goal['title'],'target_skills':len(json.loads(goal['skills'])),'diagnoses':[]}
        ctx=db.execute('SELECT graph_version FROM project_goal_contexts WHERE goal_id=?',(goal['id'],)).fetchone()
        nodes=json.loads(db.execute('SELECT nodes FROM graph_versions WHERE id=?',(ctx['graph_version'],)).fetchone()['nodes']) if ctx else []
        names={n['id']:n['name'] for n in nodes}
        for diagnosis in db.execute('SELECT id,questions,attempt_id,created_at FROM diagnoses WHERE goal_id=? ORDER BY created_at',(goal['id'],)).fetchall():
            questions=json.loads(diagnosis['questions']);candidates=[]
            for q in questions:
                if re.search(r'(课程介绍|课程描述|课程强调|教学目标)',q['prompt']):
                    candidates.append({'question_id':q['id'],'skill_name':names.get(q['skill'],q['skill']),'prompt':q['prompt'],'reason':'课程介绍记忆题，待人工复核其诊断有效性'})
            count=db.execute('SELECT count(*) FROM observations WHERE attempt_id=?',(diagnosis['attempt_id'],)).fetchone()[0] if diagnosis['attempt_id'] else 0
            item['diagnoses'].append({'id':diagnosis['id'],'submitted':bool(diagnosis['attempt_id']),'question_count':len(questions),'mapped_skills':len({q['skill'] for q in questions}),'suspect_questions':candidates,'associated_observations':count,'evidence_changed':False})
        report['goals'].append(item)
    report['database_quick_check']=db.execute('PRAGMA quick_check').fetchone()[0]
(root/'output/software-diagnostic-impact-preview-20261208.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'goals':len(report['goals']),'suspect_questions':sum(len(d['suspect_questions']) for g in report['goals'] for d in g['diagnoses']),'database_modified':False}))
