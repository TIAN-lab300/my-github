"""A normalized learning and single-choice assessment workflow, isolated from legacy goals."""
import json
from collections import defaultdict
from typing import Literal
from pydantic import BaseModel,Field,StrictInt
from fastapi import APIRouter,Depends
from app.core.db import transaction,one,rows,run,insert,uid,now,dump,audit
from app.core.security import current_user,role,fail,resource_access
from app.services.learning import bkt
router=APIRouter()

class Chapter(BaseModel):
    title:str=Field(min_length=1,max_length=200)
    position:int=Field(ge=0,le=1000)
    skill_ids:list[str]=Field(min_length=1,max_length=100)

@router.post('/learning/courses/{id}/chapters',status_code=201)
def chapter(id:str,body:Chapter,user=Depends(current_user)):
    role(user,'admin')
    with transaction() as db:
        course(db,id)
        if one(db,'SELECT id FROM learning_chapters WHERE course_id=:c AND position=:p',c=id,p=body.position):fail(409,'章节顺序已被占用')
        for sid in body.skill_ids:
            skill(db,id,sid)
        if len(set(body.skill_ids))!=len(body.skill_ids):fail(422,'知识点不能重复')
        ident=uid();insert(db,'learning_chapters',id=ident,course_id=id,title=body.title,position=body.position)
        for sid in body.skill_ids:insert(db,'learning_skill_chapters',skill_id=sid,chapter_id=ident,course_id=id)
        from app.services.curriculum_search import rebuild
        rebuild(db)
        audit(db,user['id'],'learning_chapter_created',ident)
    return {'id':ident}

class CourseSkillLink(BaseModel):
    skill_id:str=Field(min_length=1,max_length=200)
    chapter_id:str|None=None


@router.get('/admin/curriculum/skills')
def search_shareable_skills(q:str='',user=Depends(current_user)):
    role(user,'admin')
    with transaction() as db:
        return rows(db,'''SELECT s.id,s.name,c.name AS origin_course FROM curriculum_catalog_skills s
            JOIN curriculum_catalog_courses c ON c.id=s.course_id
            WHERE instr(lower(s.name),lower(:q))>0 OR instr(lower(s.id),lower(:q))>0
            ORDER BY s.name,s.id LIMIT 50''',q=q.strip()[:100])


@router.post('/admin/learning/courses/{id}/skills')
def share_course_skill(id:str,body:CourseSkillLink,user=Depends(current_user)):
    role(user,'admin')
    with transaction() as db:
        course(db,id)
        if not one(db,'SELECT id FROM curriculum_catalog_skills WHERE id=:i',i=body.skill_id):
            fail(404,'知识点不存在')
        if body.chapter_id and not one(db,'SELECT id FROM learning_chapters WHERE id=:h AND course_id=:c',h=body.chapter_id,c=id):
            fail(422,'章节不属于当前课程')
        linked=run(db,'INSERT OR IGNORE INTO curriculum_course_skills(course_id,skill_id) VALUES(:c,:s)',c=id,s=body.skill_id)
        if body.chapter_id:
            run(db,'INSERT OR IGNORE INTO learning_skill_chapters(course_id,chapter_id,skill_id) VALUES(:c,:h,:s)',c=id,h=body.chapter_id,s=body.skill_id)
        if linked.rowcount:
            from app.services.curriculum_search import rebuild
            rebuild(db)
        audit(db,user['id'],'curriculum_skill_linked',id,dump({'skill_id':body.skill_id,'chapter_id':body.chapter_id}))
    return {'ok':True}


def course(db,ident):
    c=one(db,'SELECT * FROM curriculum_catalog_courses WHERE id=:i',i=ident)
    if not c:fail(404,'课程不存在')
    return c

def skill(db,cid,sid):
    s=one(db,'SELECT s.* FROM curriculum_course_skills cs JOIN curriculum_catalog_skills s ON s.id=cs.skill_id WHERE cs.course_id=:c AND s.id=:s',c=cid,s=sid)
    if not s:fail(422,'知识点不属于所选课程')
    return s

def material(db,user,ident):
    link=one(db,'SELECT * FROM learning_material_links WHERE id=:i',i=ident)
    if not link:fail(404,'学习资料关联不存在')
    r=resource_access(db,user,link['resource_id'])
    v=one(db,'SELECT * FROM resource_versions WHERE id=:v AND resource_id=:r',v=link['resource_version_id'],r=r['id'])
    if not v or (r['status']!='published' and not (r['scope']=='private' and r['owner_id']==user['id'])) or r['current_version']!=v['id'] or v['parse_status']!='ready':
        fail(409,'关联资料已撤回或更新，请重新关联当前有效版本')
    return link

class Question(BaseModel):
    course_id:str
    skill_id:str
    prompt:str=Field(min_length=1,max_length=4000)
    kind:Literal['choice','fill','subjective']='choice'
    options:list[str]=Field(min_length=1,max_length=8)
    answer:StrictInt=0
    explanation:str=Field(min_length=1,max_length=4000)
    phase:Literal['diagnostic','practice','retest']='practice'
    source:str=Field(min_length=1,max_length=2000)

@router.get('/learning/courses/{id}/question-bank')
def course_question_bank(id:str,user=Depends(current_user)):
    role(user,'teacher','admin')
    with transaction() as db:
        selected=course(db,id)
        chapters=rows(db,"""SELECT id,title FROM learning_chapters
            WHERE course_id=:c ORDER BY position,id""",c=id)
        questions=rows(db,"""SELECT q.id,q.skill_id,s.name AS skill_name,
            (SELECT json_group_array(m.chapter_id) FROM learning_skill_chapters m WHERE m.skill_id=q.skill_id AND m.course_id=q.course_id) AS chapter_ids,
            q.prompt,q.options,q.answer,q.explanation,q.source,q.phase,q.kind
            FROM learning_question_versions q
            JOIN curriculum_catalog_skills s ON s.id=q.skill_id
            WHERE q.course_id=:c AND q.status='published'
            ORDER BY s.name,q.phase,q.question_id,q.version DESC""",c=id)
        references=rows(db,"""SELECT id,title,url,note FROM curriculum_course_links
            WHERE course_id=:c AND platform='BIT-AI' ORDER BY title,id""",c=id)
    for question in questions:
        question['options']=json.loads(question['options'])
        question['chapter_ids']=json.loads(question['chapter_ids'])
        question['chapter_id']=next(iter(question['chapter_ids']),None)
    return {'assessment_mode':selected['assessment_mode'],'chapters':chapters,'questions':questions,'references':references}


@router.post('/learning/questions',status_code=201)
def create_question(body:Question,user=Depends(current_user)):
    role(user,'admin')
    if not body.prompt.strip() or not body.explanation.strip() or not body.source.strip() or any(not x.strip() for x in body.options) or len(set(body.options))!=len(body.options) or not 0<=body.answer<len(body.options):fail(422,'题干、选项、答案或解析不合法')
    if body.kind=='choice' and len(body.options)<2:fail(422,'单选题至少需要两个选项')
    if body.kind=='fill' and (body.phase=='diagnostic' or body.answer!=0):
        fail(422,'填空题当前用于课程练习或重测')
    if body.kind=='subjective' and (body.phase!='practice' or len(body.options)<2):
        fail(422,'主观题仅用于教师布置的练习，且至少需要两个评分要点')
    with transaction() as db:
        skill(db,body.course_id,body.skill_id)
        qid=uid();vid=uid()
        insert(db,'learning_questions',id=qid,course_id=body.course_id,owner_id=user['id'],created_at=now())
        insert(db,'learning_question_versions',id=vid,question_id=qid,course_id=body.course_id,skill_id=body.skill_id,version=1,phase=body.phase,kind=body.kind,prompt=body.prompt.strip(),options=dump(body.options),answer=body.answer,explanation=body.explanation.strip(),source=body.source,created_at=now())
        from app.services.curriculum_governance import check_question
        validation=check_question(db,vid)
        if validation['status']!='passed':fail(422,'选项或可接受答案格式无效')
        audit(db,user['id'],'learning_question_drafted',vid)
    return {'id':vid,'status':'draft','automatic_validation':validation}

class Review(BaseModel):
    confirmed:bool=False

@router.post('/learning/questions/{id}/publish')
def publish_question(id:str,body:Review,user=Depends(current_user)):
    role(user,'admin')
    from app.services.curriculum_governance import check_question,review_question_content
    with transaction() as db:
        q=one(db,'SELECT * FROM learning_question_versions WHERE id=:i',i=id)
        if not q or q['status']!='draft':fail(409,'只能发布草稿题目')
        c=course(db,q['course_id'])
        if c['assessment_mode']=='project_rubric' and q['phase']!='practice':fail(409,'实践项目题目仅可用于练习')
        validation=check_question(db,id)
        knowledge=skill(db,q['course_id'],q['skill_id'])
    if validation['status']!='passed':fail(422,'题目未通过自动结构校验','QUESTION_VALIDATION_FAILED')
    teaching=None if body.confirmed else review_question_content(q,knowledge['name'])
    with transaction() as db:
        current=one(db,'SELECT * FROM learning_question_versions WHERE id=:i',i=id)
        if current!=q:fail(409,'审核期间题目已变化，请重新提交审核','QUESTION_REVISION_CHANGED')
        if teaching:
            insert(db,'curriculum_validation_events',id=uid(),revision_id=validation['revision_id'],method='automatic_teaching_v1',status=teaching['status'],checks=dump(teaching),reviewer_id=None,created_at=now())
            validation['teaching_review']=teaching['status']
        if not teaching or teaching['status']!='failed':
            run(db,"UPDATE learning_question_versions SET status='published',reviewer_id=:u WHERE id=:i",u=user['id'] if body.confirmed else None,i=id)
            if body.confirmed:
                insert(db,'curriculum_validation_events',id=uid(),revision_id=validation['revision_id'],method='human_review',status='passed',checks=dump({'confirmed':True}),reviewer_id=user['id'],created_at=now())
            audit(db,user['id'],'learning_question_published',id)
    if teaching and teaching['status']=='failed':
        fail(422,'自动教学审查未通过：'+'；'.join(teaching['issues']),'QUESTION_TEACHING_REVIEW_FAILED')
    return {'ok':True,'automatic_validation':validation,'teaching_validation':teaching,'human_reviewed':body.confirmed}

@router.post('/learning/questions/{id}/disable')
def disable_question(id:str,user=Depends(current_user)):
    role(user,'admin')
    with transaction() as db:
        if not one(db,'SELECT id FROM learning_question_versions WHERE id=:i',i=id):fail(404,'题目不存在')
        run(db,"UPDATE learning_question_versions SET status='disabled' WHERE id=:i",i=id)
        audit(db,user['id'],'learning_question_disabled',id)
    return {'ok':True}

class MaterialLink(BaseModel):
    skill_id:str
    resource_id:str
    resource_version_id:str|None=None
    locator:str=Field(default='',max_length=1000)

@router.post('/learning/courses/{id}/materials',status_code=201)
def link_material(id:str,body:MaterialLink,user=Depends(current_user)):
    role(user,'admin','teacher','student')
    with transaction() as db:
        skill(db,id,body.skill_id);r=resource_access(db,user,body.resource_id)
        v=one(db,'SELECT * FROM resource_versions WHERE id=:v',v=r['current_version'])
        if body.resource_version_id and body.resource_version_id!=r['current_version']:fail(409,'资料已更新，请刷新并重新确认关联','MATERIAL_VERSION_CHANGED')
        if r['scope']=='school':role(user,'admin')
        else:resource_access(db,user,r['id'],True)
        private=r['scope']=='private' and r['owner_id']==user['id']
        ready=v and ((v['parse_status']=='ready' and v['body'].strip()) or (r['kind']=='link' and v['parse_status']=='not_applicable'))
        if not ready or (r['status']!='published' and not private):fail(409,'请选择有权使用的已发布资料；个人资料仅本人可关联')
        old=one(db,'SELECT id FROM learning_material_links WHERE course_id=:c AND skill_id=:s AND resource_version_id=:v',c=id,s=body.skill_id,v=v['id'])
        if old:return {'id':old['id']}
        ident=uid();insert(db,'learning_material_links',id=ident,course_id=id,skill_id=body.skill_id,resource_id=r['id'],resource_version_id=v['id'],locator=body.locator)
        audit(db,user['id'],'learning_material_linked',ident)
    return {'id':ident}

@router.get('/learning/courses/{id}')
def learning_course(id:str,user=Depends(current_user)):
    with transaction() as db:
        c=course(db,id)
        from app.services.course_material_access import imported_course_materials
        c['imported_materials']=imported_course_materials(db,user,id)
        c['skills']=rows(db,'SELECT s.id,s.name,s.status FROM curriculum_course_skills cs JOIN curriculum_catalog_skills s ON s.id=cs.skill_id WHERE cs.course_id=:c ORDER BY id',c=id)
        c['chapters']=rows(db,'SELECT * FROM learning_chapters h WHERE course_id=:c AND EXISTS (SELECT 1 FROM learning_skill_chapters m WHERE m.chapter_id=h.id) ORDER BY position',c=id)
        c['project_rubrics']=[json.loads(r['payload']) for r in rows(db,'SELECT payload FROM learning_project_rubrics WHERE course_id=:c ORDER BY skill_id',c=id)]
        c['bank_releases']=rows(db,'''SELECT DISTINCT r.id,r.provenance,r.review_kind FROM learning_bank_releases r
            JOIN learning_bank_release_items i ON i.release_id=r.id
            JOIN learning_question_versions v ON v.id=i.question_version_id WHERE v.course_id=:c''',c=id)
        for s in c['skills']:
            s['materials']=[]
            from app.services.course_material_access import visible_materials
            s['materials']=visible_materials(db,user,id,s['id'])
            if user['role']=='admin':
                s['outdated_materials']=rows(db,"SELECT m.id,m.resource_id,m.resource_version_id,m.locator,r.title,r.current_version,r.status FROM learning_material_links m JOIN resources r ON r.id=m.resource_id WHERE m.course_id=:c AND m.skill_id=:s AND r.scope='school' AND m.resource_version_id!=r.current_version",s=s['id'],c=id)
            s['question_counts']={p:one(db,"SELECT COUNT(DISTINCT question_id) n FROM learning_question_versions WHERE course_id=:c AND skill_id=:s AND phase=:p AND status='published'",c=id,s=s['id'],p=p)['n'] for p in ('diagnostic','practice','retest')}
        if user['role']=='admin':
            c['all_chapters']=rows(db,'SELECT id,title FROM learning_chapters WHERE course_id=:c ORDER BY position,id',c=id)
            c['question_drafts']=rows(db,"SELECT id,skill_id,prompt,status,phase,kind,options,answer,explanation,source FROM learning_question_versions WHERE course_id=:c ORDER BY created_at DESC",c=id)
            for q in c['question_drafts']:q['options']=json.loads(q['options'])
    return c

class Study(BaseModel):
    session_id:str=Field(min_length=1,max_length=100)
    minutes:int=Field(ge=1,le=1440)
    note:str=Field(default='',max_length=1000)

@router.post('/learning/materials/{id}/study')
def study(id:str,body:Study,user=Depends(current_user)):
    role(user,'student')
    with transaction() as db:
        material(db,user,id)
        existing=one(db,'SELECT * FROM learning_sessions WHERE id=:i',i=body.session_id)
        if existing and (existing['student_id']!=user['id'] or existing['material_link_id']!=id):fail(409,'学习会话标识冲突')
        if existing:run(db,'UPDATE learning_sessions SET minutes=:m,note=:n WHERE id=:i',m=body.minutes,n=body.note,i=body.session_id)
        else:insert(db,'learning_sessions',id=body.session_id,student_id=user['id'],material_link_id=id,minutes=body.minutes,note=body.note,created_at=now())
        if not existing or existing['minutes']!=body.minutes or existing['note']!=body.note:
            from app.core.db import touch
            touch(db,user['id'])
    return {'ok':True,'message':'学习记录已保存；学习时长不直接提高掌握度'}

class Paper(BaseModel):
    course_id:str
    skill_ids:list[str]=Field(min_length=1,max_length=30)
    phase:Literal['diagnostic','practice','retest']='practice'
    per_skill:int=Field(default=2,ge=1,le=5)
    kind:Literal['all','choice','fill']='all'


class GapFill(BaseModel):
    skill_ids:list[str]=Field(min_length=1,max_length=12)
    phase:Literal['diagnostic','practice','retest']='diagnostic'


@router.post('/learning/courses/{id}/content-gaps/fill')
def fill_course_content_gaps(id:str,body:GapFill,user=Depends(current_user)):
    """Search public references and stage reusable local drafts for missing bank coverage."""
    if len(set(body.skill_ids))!=len(body.skill_ids):fail(422,'知识点不能重复')
    with transaction() as db:
        course(db,id)
        nodes=[]
        for sid in body.skill_ids:
            item=skill(db,id,sid)
            count=one(db,'''SELECT COUNT(DISTINCT question_id) n FROM learning_question_versions
                WHERE course_id=:c AND skill_id=:s AND phase=:p AND status='published' ''',c=id,s=sid,p=body.phase)['n']
            if count==0:nodes.append({'id':sid,'name':item['name']})
    if not nodes:
        return {'generated':0,'message':'所选知识点已有可用题目，无需联网补齐'}
    from app.services.public_diagnostic import fill_missing
    report={};generated=fill_missing(nodes,report)
    with transaction() as db:
        # Recheck the course mapping after the network/model call.
        for node in nodes:skill(db,id,node['id'])
        from app.services.content_gap_filler import persist_generated
        stored=persist_generated(db,user['id'],None,generated,body.phase+'_question')
    return {'generated':len(generated),'stored':stored,'coverage_gaps':[
        {'skill_id':node['id'],'name':node['name'],'reason':report.get(node['id'])}
        for node in nodes if node['id'] in report],
        'message':'联网内容已保存为个人资料和题库草稿；审核发布后可供正式组卷复用。'}

def available_questions(db,user,course_id,skill_id,phase,kind="all"):
    candidates=rows(db,"SELECT v.* FROM learning_question_versions v WHERE course_id=:c AND skill_id=:s AND phase=:p AND status='published' AND kind!='subjective' AND NOT EXISTS (SELECT 1 FROM learning_question_versions newer WHERE newer.question_id=v.question_id AND newer.status='published' AND newer.version>v.version) ORDER BY question_id",c=course_id,s=skill_id,p=phase)
    if kind!='all':
        candidates=[question for question in candidates if question['kind']==kind]
    if phase=='retest':
        exposed={r['question_id'] for r in rows(db,'SELECT v.question_id FROM learning_assessment_items i JOIN learning_assessments a ON a.id=i.assessment_id JOIN learning_question_versions v ON v.id=i.question_version_id WHERE a.student_id=:u',u=user['id'])}
        candidates=[q for q in candidates if q['question_id'] not in exposed]
    linked=one(db,"SELECT b.goal_id FROM course_goal_bindings b JOIN goals g ON g.id=b.goal_id WHERE b.course_id=:c AND g.student_id=:u AND g.status!='archived'",c=course_id,u=user['id'])
    if linked:
        from app.services.assessment_sessions import recover_history,question_keys
        recover_history(db,user['id'])
        seen={r['identity'] for r in rows(db,'SELECT identity FROM question_exposures WHERE student_id=:u',u=user['id'])}
        candidates=[q for q in candidates if not any(k in seen for k in question_keys(q))]
    from app.services.curriculum_governance import usable_question
    return [question for question in candidates if usable_question(db,question,phase)]

@router.get('/learning/courses/{id}/assessment-readiness')
def assessment_readiness(id:str,phase:Literal['diagnostic','practice','retest']='practice',kind:Literal['all','choice','fill']='all',user=Depends(current_user)):
    role(user,'student')
    with transaction() as db:
        c=course(db,id)
        skills=rows(db,'SELECT s.id,s.name FROM curriculum_course_skills cs JOIN curriculum_catalog_skills s ON s.id=cs.skill_id WHERE cs.course_id=:c ORDER BY id',c=id)
        for s in skills:
            s['available_count']=len(available_questions(db,user,id,s['id'],phase,kind)) if c['assessment_mode']!='project_rubric' or phase=='practice' else 0
    return {'phase':phase,'project_mode':c['assessment_mode']=='project_rubric','skills':skills}

@router.post('/learning/assessments',status_code=201)
def create_paper(body:Paper,user=Depends(current_user)):
    role(user,'student')
    if len(set(body.skill_ids))!=len(body.skill_ids):fail(422,'知识点不能重复')
    with transaction() as db:
        if course(db,body.course_id)['assessment_mode']=='project_rubric' and body.phase!='practice':fail(409,'该课程仅开放辅助练习，项目成果仍按教师量规验收')
        chosen=[];missing=[]
        for sid in body.skill_ids:
            s=skill(db,body.course_id,sid)
            candidates=available_questions(db,user,body.course_id,sid,body.phase,body.kind)
            if len(candidates)<body.per_skill:missing.append(f"{s['name']}（可用{len(candidates)}题，需要{body.per_skill}题）")
            chosen+=candidates[:body.per_skill]
        if missing:fail(409,'无法组卷：'+ '；'.join(missing)+'。请减少题数、选择其他知识点，或请管理员补齐并发布对应用途题目；重测排除已见题。','QUESTION_COVERAGE_GAP')
        ident=uid();insert(db,'learning_assessments',id=ident,student_id=user['id'],course_id=body.course_id,phase=body.phase,created_at=now())
        for position,q in enumerate(chosen):insert(db,'learning_assessment_items',id=uid(),assessment_id=ident,question_version_id=q['id'],skill_id=q['skill_id'],position=position,snapshot=dump(q))
    return {'id':ident}

def owned(db,user,id):
    a=one(db,'SELECT * FROM learning_assessments WHERE id=:i AND student_id=:u',i=id,u=user['id'])
    if not a:fail(404,'试卷不存在')
    return a

@router.get('/learning/assessments/{id}')
def paper(id:str,user=Depends(current_user)):
    with transaction() as db:
        a=owned(db,user,id);items=rows(db,'SELECT * FROM learning_assessment_items WHERE assessment_id=:i ORDER BY position',i=id)
        a['questions']=[]
        for item in items:
            q=json.loads(item['snapshot'])
            kind=q.get('kind','choice')
            options=json.loads(q['options'])
            public={'id':item['id'],'skill_id':item['skill_id'],'prompt':q['prompt'],'kind':kind,
                    'options':options if kind=='choice' else []}
            if a['status']=='submitted':
                public.update(answer=q['answer'],explanation=q['explanation'],source=q['source'])
                if kind=='fill':public['accepted_answers']=options
            a['questions'].append(public)
        a['draft_answers']=json.loads(a['draft_answers'])
        if a['status']=='submitted':
            a['evaluation']=one(db,'SELECT * FROM learning_evaluations WHERE assessment_id=:i',i=id)
            a['skill_evaluations']=rows(db,'SELECT * FROM learning_skill_evaluations WHERE assessment_id=:i',i=id)
    return a

class Answers(BaseModel):
    answers:dict[str,StrictInt|str]

def validate_answers(items,answers,partial=False):
    ids={i['id'] for i in items}
    if not set(answers)<=ids or (not partial and set(answers)!=ids):fail(422,'请完成所有题目，不能提交额外题号')
    for item in items:
        if item['id'] not in answers:continue
        value=answers[item['id']]
        q=json.loads(item['snapshot'])
        if q.get('kind')=='fill':
            from app.services.curriculum_governance import normalize_fill_answer
            if not isinstance(value,str) or len(value)>200 or (not partial and not normalize_fill_answer(value)):
                fail(422,'请填写不超过200字的答案')
        elif type(value) is not int or not 0<=value<len(json.loads(q['options'])):
            fail(422,'选项超出范围')

@router.put('/learning/assessments/{id}/draft')
def save_draft(id:str,body:Answers,user=Depends(current_user)):
    with transaction() as db:
        if owned(db,user,id)['status']!='open':fail(409,'已交卷，不能修改')
        items=rows(db,'SELECT * FROM learning_assessment_items WHERE assessment_id=:i',i=id);validate_answers(items,body.answers,True)
        run(db,'UPDATE learning_assessments SET draft_answers=:a WHERE id=:i',a=dump(body.answers),i=id)
    return {'ok':True}

@router.post('/learning/assessments/{id}/submit')
def submit(id:str,body:Answers,user=Depends(current_user)):
    with transaction() as db:
        a=owned(db,user,id)
        if a['status']=='submitted':
            if json.loads(a['draft_answers'])!=body.answers:fail(409,'已交卷，答案不能更改')
            return {'ok':True,'already_submitted':True}
        items=rows(db,'SELECT * FROM learning_assessment_items WHERE assessment_id=:i ORDER BY position',i=id);validate_answers(items,body.answers)
        groups=defaultdict(list)
        for item in items:
            q=one(db,'SELECT status FROM learning_question_versions WHERE id=:i',i=item['question_version_id'])
            if not q or q['status']!='published':fail(409,'试卷中存在停用题目，请重新组卷')
            snapshot=json.loads(item['snapshot'])
            value=body.answers[item['id']]
            text=value if snapshot.get('kind')=='fill' else None
            if text is not None:
                from app.services.curriculum_governance import normalize_fill_answer
                correct=int(normalize_fill_answer(text) in {normalize_fill_answer(answer) for answer in json.loads(snapshot['options'])})
            else:
                correct=int(value==snapshot['answer'])
            insert(db,'learning_responses',item_id=item['id'],selected_option=-1 if text is not None else value,
                   submitted_text=text,correct=correct)
            groups[item['skill_id']].append(correct)
        for sid,values in groups.items():
            old=one(db,'SELECT e.probability,e.evidence_count FROM learning_skill_evaluations e JOIN learning_assessments a ON a.id=e.assessment_id WHERE a.student_id=:u AND e.skill_id=:s ORDER BY a.submitted_at DESC,a.rowid DESC LIMIT 1',u=user['id'],s=sid)
            probability=old['probability'] if old else .2
            for correct in values:probability=bkt(probability,bool(correct))
            insert(db,'learning_skill_evaluations',assessment_id=id,skill_id=sid,correct_count=sum(values),total_count=len(values),probability=probability,evidence_count=(old['evidence_count'] if old else 0)+len(values))
        correct=sum(sum(v) for v in groups.values());insert(db,'learning_evaluations',assessment_id=id,correct_count=correct,total_count=len(items),score=100*correct/len(items),rule_version='objective-v2/bkt-v1' if any(json.loads(item['snapshot']).get('kind')=='fill' for item in items) else 'single-choice-v1/bkt-v1',created_at=now())
        run(db,"UPDATE learning_assessments SET status='submitted',draft_answers=:a,submitted_at=:t WHERE id=:i",a=dump(body.answers),t=now(),i=id)
        audit(db,user['id'],'learning_assessment_submitted',id)
        from app.services.course_planning import sync_assessment
        sync_assessment(db,id)
    return {'ok':True}

@router.get('/learning/courses/{id}/progress')
def progress(id:str,user=Depends(current_user)):
    role(user,'student')
    with transaction() as db:
        course(db,id)
        result=rows(db,'SELECT s.id,s.name FROM curriculum_course_skills cs JOIN curriculum_catalog_skills s ON s.id=cs.skill_id WHERE cs.course_id=:c ORDER BY id',c=id)
        for s in result:
            s['study_minutes']=one(db,'SELECT COALESCE(SUM(l.minutes),0) n FROM learning_sessions l JOIN learning_material_links m ON m.id=l.material_link_id WHERE l.student_id=:u AND m.skill_id=:s',u=user['id'],s=s['id'])['n']
            s['evaluation']=one(db,'SELECT e.* FROM learning_skill_evaluations e JOIN learning_assessments a ON a.id=e.assessment_id WHERE a.student_id=:u AND e.skill_id=:s ORDER BY a.submitted_at DESC,a.rowid DESC LIMIT 1',u=user['id'],s=s['id'])
        history=rows(db,'SELECT a.id,a.phase,a.status,a.created_at,e.score FROM learning_assessments a LEFT JOIN learning_evaluations e ON e.assessment_id=a.id WHERE a.student_id=:u AND a.course_id=:c ORDER BY a.created_at DESC',u=user['id'],c=id)
    return {'skills':result,'assessments':history}


class MappingReview(BaseModel):
    skill_id:str
    graph_skill_id:str
    graph_version:str
    confirmed:bool

@router.post('/learning/courses/{id}/planning-mappings',status_code=201)
def map_skill(id:str,body:MappingReview,user=Depends(current_user)):
    role(user,'admin')
    from app.services.planning_rules import graph_snapshot
    with transaction() as db:
        skill(db,id,body.skill_id)
        graph,version=graph_snapshot(db)
        if not body.confirmed:fail(422,'请确认两侧知识点代表相同能力，不能只按名称推测')
        if body.graph_version!=version:fail(409,'图谱版本已变化，请刷新后审核')
        if body.graph_skill_id not in {n['id'] for n in graph}:fail(422,'图谱知识点不存在')
        old=one(db,'SELECT * FROM curriculum_graph_mappings WHERE graph_version=:v AND (skill_id=:s OR graph_skill_id=:g)',v=version,s=body.skill_id,g=body.graph_skill_id)
        incompatible=one(db,'SELECT id FROM curriculum_graph_mappings WHERE graph_skill_id=:g AND skill_id!=:s',g=body.graph_skill_id,s=body.skill_id)
        if incompatible:fail(409,'此图谱技能已用于另一课程知识点，不能复用编号混合历史证据，请建立独立技能编号')
        if old:
            if old['skill_id']==body.skill_id and old['graph_skill_id']==body.graph_skill_id:return old
            fail(409,'该知识点已存在映射；为保持证据可追溯，本版本不允许覆盖或多课程共用映射')
        ident=uid();insert(db,'curriculum_graph_mappings',id=ident,course_id=id,skill_id=body.skill_id,
            graph_version=version,graph_skill_id=body.graph_skill_id,reviewer_id=user['id'],created_at=now())
        audit(db,user['id'],'course_mapping_reviewed',ident)
    return {'id':ident}

@router.get('/learning/courses/{id}/planning-readiness')
def planning_readiness(id:str,user=Depends(current_user)):
    from app.services.planning_rules import graph_snapshot
    with transaction() as db:
        c=course(db,id);graph,version=graph_snapshot(db)
        mappings=rows(db,'SELECT * FROM curriculum_graph_mappings WHERE course_id=:c AND graph_version=:v',c=id,v=version)
        result=[]
        for s in rows(db,'SELECT s.id,s.name FROM curriculum_course_skills cs JOIN curriculum_catalog_skills s ON s.id=cs.skill_id WHERE cs.course_id=:c ORDER BY id',c=id):
            m=next((m for m in mappings if m['skill_id']==s['id']),None)
            counts={p:one(db,"SELECT COUNT(DISTINCT question_id) n FROM learning_question_versions WHERE course_id=:c AND skill_id=:s AND phase=:p AND status='published'",c=id,s=s['id'],p=p)['n'] for p in ('diagnostic','practice','retest')}
            materials=one(db,"""SELECT COUNT(*) n FROM learning_material_links l JOIN resources r ON r.id=l.resource_id
                JOIN resource_versions v ON v.id=l.resource_version_id WHERE l.skill_id=:s AND r.status='published'
                AND r.current_version=v.id AND v.parse_status='ready' AND v.index_status='indexed'""",s=s['id'])['n']
            gaps=[]
            if not m:gaps.append('待审核图谱映射')
            for p,label in [('diagnostic','初测'),('practice','练习'),('retest','重测')]:
                if not counts[p]:gaps.append(label+'题不足')
            if not materials:gaps.append('缺少可检索正文')
            result.append({**s,'mapping':m,'question_counts':counts,'material_count':materials,'gaps':gaps})
        goals=rows(db,'''SELECT g.id,g.title,g.status FROM goals g JOIN course_goal_bindings b ON b.goal_id=g.id
            WHERE b.course_id=:c AND g.student_id=:u ORDER BY g.created_at DESC''',c=id,u=user['id'])
        from app.services.curriculum_governance import coverage
        inventory=coverage(db,[item['id'] for item in result],course_id=id)
        from app.services.curriculum_governance import material_availability
        for item in inventory['skills']:
            item['material_availability']=material_availability(db,user,item['skill_id'])
        direct_goals=rows(db,"""SELECT DISTINCT g.id,g.title,g.status FROM goals g JOIN project_goal_contexts p ON p.goal_id=g.id
            JOIN json_each(p.skill_ids) j JOIN curriculum_catalog_skills s ON s.id=j.value
            WHERE g.student_id=:u AND s.course_id=:c AND json_extract(p.analysis,'$.goal_type')='course'""",u=user['id'],c=id)
    return {'graph_version':version,'graph':graph,'skills':result,'goals':goals+direct_goals,'project_mode':c['assessment_mode']=='project_rubric','coverage':inventory}

from app.schemas import GoalInput
class CourseGoal(GoalInput):
    assessment_id:str

@router.post('/learning/courses/{id}/goals',status_code=201)
def course_goal(id:str,body:CourseGoal,user=Depends(current_user)):
    role(user,'student')
    from app.services import engineering_goals as catalog_goals
    from app.services.course_planning import validate_versions
    from app.services.learning import mastery

    with transaction() as db:
        c=course(db,id)
        assessment=owned(db,user,body.assessment_id)
        if assessment['course_id']!=id or assessment['status']!='submitted' or assessment['phase']!='diagnostic':
            fail(409,'请选择本课程已提交的首次诊断试卷')
        if c['assessment_mode']=='project_rubric':fail(409,'项目课程须使用教师量规评价')
        existing=one(db,'SELECT goal_id FROM course_goal_bindings WHERE initial_assessment_id=:a',a=assessment['id'])
        if existing:return {'id':existing['goal_id'],'already_created':True}
        proposal_id='course-assessment:'+assessment['id']
        existing=one(db,'SELECT confirmed_goal_id FROM project_goal_proposals WHERE id=:i AND student_id=:u',i=proposal_id,u=user['id'])
        if existing and existing['confirmed_goal_id']:return {'id':existing['confirmed_goal_id'],'already_created':True}
        items=rows(db,'SELECT * FROM learning_assessment_items WHERE assessment_id=:a ORDER BY position',a=assessment['id'])
        targets=list(dict.fromkeys(item['skill_id'] for item in items))
        expanded,relation=catalog_goals.scope(db,targets)
        validate_versions(db,[{'course_question_version_id':item['question_version_id']} for item in items])
        analysis={'goal_type':'course','skill_ids':targets,'skills':expanded,'relation_version':relation,
                  'summary':c['name']+'课程初测与学习目标','uncovered_capabilities':[]}
        insert(db,'project_goal_proposals',id=proposal_id,student_id=user['id'],description=body.title,
               mode='manual_catalog',analysis=dump(analysis),created_at=now())
        goal=catalog_goals.confirm(proposal_id,user,{**body.model_dump(),'confirmed':True},connection=db)
        gid=goal['id']
        questions=[]
        for item in items:
            question=json.loads(item['snapshot'])
            options=question['options']
            questions.append({'id':item['id'],'skill':item['skill_id'],'question_id':question['question_id'],
                'prompt':question['prompt'],'options':json.loads(options) if isinstance(options,str) else options,
                'answer':str(question['answer']),'explanation':question['explanation'],
                'course_question_version_id':item['question_version_id'],'source':question['source']})
        # The diagnostic points to an attempt for this goal. Evidence already imported
        # from the original course assessment stays in the shared evidence ledger.
        attempt_id=uid()
        evaluation=one(db,'SELECT correct_count,total_count FROM learning_evaluations WHERE assessment_id=:a',a=assessment['id'])
        if not evaluation or not evaluation['total_count']:fail(409,'课程初测缺少有效评分记录')
        insert(db,'attempts',id=attempt_id,student_id=user['id'],goal_id=gid,answers='{}',feedback='[]',
               status='scored',minutes=0,score=evaluation['correct_count']/evaluation['total_count'],created_at=now())
        diagnosis_id=uid()
        insert(db,'diagnoses',id=diagnosis_id,goal_id=gid,student_id=user['id'],goal_version=1,
               bank_version='course:'+id,questions=dump(questions),attempt_id=attempt_id,
               mastery_snapshot=dump(mastery(db,user['id'])),created_at=now())
        audit(db,user['id'],'course_goal_created',gid)
    return {'id':gid,'diagnosis_id':diagnosis_id,'message':'课程初测已纳入目标证据，未测先修保留为未知'}


@router.get('/learning/courses/{id}/structure')
def course_structure(id:str,user=Depends(current_user)):
    from app.services.curriculum_structure import structure
    with transaction() as db:
        course(db,id)
        return structure(db,id)
