"""Stage three reviewed-source question drafts without publishing them."""
import json
from app.core.db import transaction,one,insert,now,dump,audit
from app.services.curriculum_governance import check_question
from link_python_builtins import COURSE,SKILL,RESOURCE,VERSION,HASH

SOURCE_URL='https://docs.python.org/zh-cn/3.14/builtins/functions.html'
QUESTIONS=[
    ('diagnostic','len','对 Python 列表 items = ["a", "b", "c"] 执行 len(items)，结果是什么？',
     ['3','2','最后一个元素 "c"','列表占用的字节数'],0,
     'len() 返回对象中的项目数量；该列表有三个元素。'),
    ('practice','enumerate','遍历 ["甲", "乙"] 时，需要同时取得从 0 开始的序号和元素，应该使用哪个内置函数？',
     ['enumerate()','sum()','sorted()','type()'],0,
     'enumerate() 在遍历可迭代对象时生成包含计数值和元素的二元组，默认从 0 开始。'),
    ('retest','range','执行 list(range(2, 7, 2)) 会得到什么？',
     ['[2, 4, 6]','[2, 4, 6, 7]','[2, 3, 4, 5, 6]','[0, 2, 4, 6]'],0,
     'range(start, stop, step) 从 2 开始、步长为 2，且不包含终点 7。'),
]

def apply():
    with transaction() as db:
        source=one(db,'''SELECT r.status,r.scope,r.current_version,v.hash,v.review_status
            FROM resources r JOIN resource_versions v ON v.id=r.current_version WHERE r.id=:r''',r=RESOURCE)
        if not source or source['status']!='published' or source['scope']!='school' or source['current_version']!=VERSION or source['hash']!=HASH or source['review_status']!='approved':
            raise ValueError('Reviewed source changed')
        if not one(db,'SELECT 1 FROM curriculum_course_skills WHERE course_id=:c AND skill_id=:s',c=COURSE,s=SKILL):
            raise ValueError('Course skill link missing')
        admin=one(db,"SELECT id FROM users WHERE role='admin' AND status='active' ORDER BY created_at,id LIMIT 1")
        if not admin:raise ValueError('Active administrator required')
        output=[]
        for phase,locator,prompt,options,answer,explanation in QUESTIONS:
            qid='python-builtins-20261201-'+phase
            vid=qid+'-v1'
            existing=one(db,'SELECT id,status,prompt FROM learning_question_versions WHERE id=:i',i=vid)
            if existing:
                if existing['status']!='draft' or existing['prompt']!=prompt:raise ValueError('Question identity changed: '+vid)
                output.append(vid);continue
            insert(db,'learning_questions',id=qid,course_id=COURSE,owner_id=admin['id'],created_at=now())
            insert(db,'learning_question_versions',id=vid,question_id=qid,course_id=COURSE,skill_id=SKILL,
                version=1,phase=phase,kind='choice',prompt=prompt,options=dump(options),answer=answer,
                explanation=explanation,source=dump({'kind':'public_reference','title':'Python 3.14 官方文档：内置函数',
                    'url':SOURCE_URL,'review':'question_draft'}),status='draft',created_at=now())
            insert(db,'question_source_citations',question_version_id=vid,resource_version_id=VERSION,
                source_url=SOURCE_URL,locator=locator+'() 条目',excerpt_hash=HASH,created_at=now())
            validation=check_question(db,vid)
            if validation['status']!='passed':raise ValueError('Question structure invalid: '+vid)
            audit(db,admin['id'],'learning_question_drafted',vid)
            output.append(vid)
    return {'course_id':COURSE,'skill_id':SKILL,'draft_question_versions':output}

if __name__=='__main__':print(json.dumps(apply(),ensure_ascii=False))
