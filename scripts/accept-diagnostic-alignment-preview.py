"""Real cloud acceptance through admin-only preview; no student paper or score writes."""
import hashlib,json,os,sqlite3
from pathlib import Path
import httpx
root=Path(__file__).resolve().parents[1]
def state():
    with sqlite3.connect((root/'backend/data/zhixing.db').as_uri()+'?mode=ro',uri=True) as db:
        db.execute('BEGIN')
        return {t:hashlib.sha256(json.dumps(db.execute('SELECT * FROM '+t+' ORDER BY 1').fetchall()).encode()).hexdigest() for t in ('goals','paths','diagnoses','attempts','observations')}
topic={'id':'software-lifecycle-fixture','name':'掌握软件生命周期各阶段目标与交付物'}
good={'title':'软件工程隔离教学案例','excerpt':'需求阶段明确用户需要、约束与验收条件，形成需求说明；设计阶段给出系统结构、模块职责和接口契约。测试阶段按已确定的验收条件检查软件行为并记录缺陷。以上为隔离验收原创正文，不是正式学校教材。'}
hardware={'title':'硬件教学隔离案例','excerpt':'处理器从存储器取出指令并译码，然后执行相应运算。运算器进行算术和逻辑运算，存储器保存指令与数据。这段正文只描述计算机硬件组成，不涉及软件开发阶段或工程交付物。'}
intro={'title':'课程宣传隔离案例','excerpt':'本课程旨在提升学习兴趣与综合素养，采用线上线下混合教学。欢迎同学积极选课，课程安排以平台公告为准；完成课程可获得相应学习证明。'}
question={'prompt':'团队要在设计阶段明确模块间交换的数据格式，哪项交付物最直接？','options':['接口契约','硬件处理器型号','课程招生广告','课堂签到表'],'answer':0,'explanation':'设计阶段的接口契约规定模块间数据交换格式。'}
cases=[('hardware_mismatch',hardware,None,False),('promotion_only',intro,None,False),('supported_source',good,None,True),('supported_question',good,question,True),('intro_question',good,{**question,'prompt':'根据课程介绍，本课程强调哪种教学方式？'},False)]
cases.append(('technical_question_mismatch',good,{'prompt':'计算机处理器的运算器主要负责什么？','options':['算术和逻辑运算','需求访谈','编写项目验收报告','课程报名管理'],'answer':0,'explanation':'运算器完成硬件算术与逻辑运算，此题并不测量软件生命周期。'},False))
before=state();report={'contract':'goal-diagnostic-alignment-v1','cases':[],'student_papers_created':0,'published':False}
with httpx.Client(base_url='http://127.0.0.1:8000/api/v1',trust_env=False,timeout=45) as client:
    response=client.post('/auth/login',json={'username':'admin','password':os.environ['ZHIXING_ACCEPTANCE_PASSWORD']});response.raise_for_status()
    try:
        for name,source,q,expected in cases:
            response=client.post('/admin/diagnostics/alignment-preview',json={'topic':topic,'source':source,'question':q})
            if response.status_code==404:raise RuntimeError('Preview route not loaded; restart required, no student records changed')
            response.raise_for_status();result=response.json()
            assert result['preview_only'] and not result['paper_created'] and not result['learning_evidence_written']
            valid_verdict=result['code']=='passed' if expected else result['code'] in ('SOURCE_NOT_RELEVANT','SOURCE_INTRO_ONLY','SOURCE_SUPPORT_NOT_VERIFIED','QUESTION_INTRO_ONLY','QUESTION_SKILL_MISMATCH')
            report['cases'].append({'case':name,'expected_accepted':expected,**result,'passed':result['accepted']==expected and valid_verdict})
            (root/'output/diagnostic-alignment-cloud-acceptance-20261208.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    finally:client.post('/auth/logout')
report['protected_state_unchanged']=state()==before
report['passed']=report['protected_state_unchanged'] and all(c['passed'] for c in report['cases'])
(root/'output/diagnostic-alignment-cloud-acceptance-20261208.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'passed':report['passed'],'cases':len(report['cases']),'protected_state_unchanged':report['protected_state_unchanged']}))
