"""Reusable preflight for original drafts in missing chapter slots; no formal writes."""
import json,sqlite3
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def build(data):
    inventory=json.loads((ROOT/'output/course-content-inventory-20261208.json').read_text(encoding='utf-8'))
    packages=[]
    with sqlite3.connect((ROOT/'backend/data/zhixing.db').as_uri()+'?mode=ro',uri=True) as db:
        for cid,(prefix,source,lessons) in data.items():
            assert prefix.replace('-','').isalnum()
            name=db.execute('SELECT name FROM curriculum_catalog_courses WHERE id=?',(cid,)).fetchone()[0]
            chapter=db.execute('SELECT id,title FROM learning_chapters WHERE course_id=? ORDER BY position LIMIT 1',(cid,)).fetchone()
            canonical=db.execute('SELECT s.id,s.name FROM learning_skill_chapters sc JOIN curriculum_catalog_skills s ON s.id=sc.skill_id WHERE sc.course_id=? AND sc.chapter_id=? ORDER BY s.id',(cid,chapter[0])).fetchall()
            by_name={title:(body,qs) for title,body,qs in lessons};assert len(by_name)==len(lessons)
            missing={s['skill_id'] for s in inventory['skills'] if s['course_id']==cid and chapter[1] in s['chapters'] and s['action']=='需补充内容'}
            selected=[(sid,title) for sid,title in canonical if title in by_name]
            assert {s for s,_ in selected}==missing and len(selected)==len(lessons),'Only author missing slots; preserve reuse candidates'
            units=[];prompts=set()
            for index,(sid,title) in enumerate(selected):
                body,questions=by_name[title];assert len(body)>=200 and len(questions)==3
                assert db.execute("SELECT count(*) FROM learning_question_versions WHERE course_id=? AND skill_id=? AND status IN ('draft','published')",(cid,sid)).fetchone()[0]==0
                qs=[]
                for i,(prompt,options,explanation) in enumerate(questions):
                    assert prompt not in prompts and len(options)==len(set(options))==4 and explanation;prompts.add(prompt)
                    shift=(index+i)%4;rotated=options[shift:]+options[:shift]
                    qs.append(dict(skill_id=sid,kind='choice',phase=('diagnostic','practice','retest')[i],prompt=prompt,options=rotated,answer=rotated.index(options[0]),explanation=explanation))
                units.append(dict(skill_id=sid,title=title,body=body,source_url=source,questions=qs))
            package=dict(course_id=cid,course_label=name,source_marker=prefix+'-draft-20261208',units=units,units_count=len(units),questions_count=3*len(units),human_review_complete=False,publish_allowed=False,coverage_scope='本批仅补首章“'+chapter[1]+'”的缺失知识点，不代表整门课程已齐备；已有候选保留待复用审核。',source_scope='项目原创导学与题目；外部链接只供核查及补充阅读，不复制来源正文，不宣称校方大纲核准。')
            path=ROOT/f'output/{prefix}-complete-teaching-drafts-20261208.json';assert not path.exists(),'Preserve existing reviewed package'
            packages.append((path,package))
    for path,package in packages:path.write_text(json.dumps(package,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'courses':len(packages),'units':sum(v['units_count'] for _,v in packages),'questions':sum(v['questions_count'] for _,v in packages),'published':False}))
