import sqlite3,json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
paper=json.loads((root/'output/formal-rag-paper-20261207.json').read_text(encoding='utf-8'))
preflight=json.loads((root/'output/formal-three-role-preflight-20261207.json').read_text(encoding='utf-8'))
cid=preflight['shared_active_classes'][0]['id']
db=sqlite3.connect((root/'backend/data/zhixing.db').as_uri()+'?mode=ro',uri=True);db.row_factory=sqlite3.Row
def query(sql,args=()):return [dict(r) for r in db.execute(sql,args)]
assessment=query('SELECT student_id FROM learning_assessments WHERE id=?',(paper['paper_id'],))[0]
student=assessment['student_id']
links=query('''SELECT DISTINCT e.origin,o.class_id FROM learning_assessment_items i
 JOIN project_evidence_links e ON e.question_id=json_extract(i.snapshot,'$.question_id') AND e.student_id=?
 JOIN observations o ON o.id=e.observation_id WHERE i.assessment_id=?''',(student,paper['paper_id']))
shares=query('SELECT class_id FROM class_portrait_shares WHERE class_id=? AND student_id=?',(cid,student))
report={'read_only':True,'paper_id':paper['paper_id'],'class_id':cid,'matching_project_evidence_links':links,
        'matching_class_scoped_evidence_count':sum(link['class_id']==cid for link in links),
        'personal_portrait_sharing_enabled':bool(shares),
        'implementation_boundary':'班级掌握度按带 class_id 的 observations 计算；个人画像共享只提供画像分数和证据摘要，不等于共享逐题课程试卷。',
        'decision':'不自动把个人课程成绩转成班级掌握度证据；需要单独设计显式授权及课程/班级绑定。'}
db.close()
(root/'output/rag-class-evidence-readonly-20261207.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'matching_class_scoped_evidence_count':report['matching_class_scoped_evidence_count'],'personal_portrait_sharing_enabled':bool(shares)}))
