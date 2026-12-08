import pytest
from app.services.diagnostic_alignment import review

TOPIC={'id':'lifecycle','name':'软件生命周期阶段目标与交付物'}
SOURCE={'title':'软件工程正文','url':'https://example.org/lesson','excerpt':'需求阶段明确用户需要和验收条件，设计阶段描述系统结构与接口。'}

@pytest.mark.parametrize('changes,code',[
    ({'relevant':False},'SOURCE_NOT_RELEVANT'),
    ({'substantive':False},'SOURCE_INTRO_ONLY'),
    ({'question_valid':False},'QUESTION_SKILL_MISMATCH'),
    ({'supporting_quote':'这段引用根本不在原始正文中'},'SOURCE_SUPPORT_NOT_VERIFIED'),
    ({'relevant':'true'},'ALIGNMENT_REVIEW_INVALID'),
])
def test_rejects_mismatch_intro_and_fabricated_evidence(monkeypatch,changes,code):
    result={'relevant':True,'substantive':True,'question_valid':True,'supporting_quote':'需求阶段明确用户需要和验收条件','reason':'正文说明生命周期交付内容'}
    result.update(changes)
    monkeypatch.setattr('app.services.engineering_goals.model_call',lambda *a,**k:(result,'fixture'))
    assert review(TOPIC,SOURCE)==(False,code)


def test_accepts_supported_content_with_explicit_blueprint(monkeypatch):
    captured={}
    def model(agent,payload,**kwargs):
        captured.update(payload)
        return {'relevant':True,'substantive':True,'question_valid':True,'supporting_quote':'需求阶段明确用户需要和验收条件','reason':'正文直接支持需求阶段目标'},'fixture'
    monkeypatch.setattr('app.services.engineering_goals.model_call',model)
    assert review(TOPIC,SOURCE)==(True,'passed')
    assert captured['blueprint']['skill_id']=='lifecycle'
    assert '不认证完整实操能力' in captured['blueprint']['evidence_boundary']


@pytest.mark.parametrize('prompt',[
    '根据《计算机组成原理》课程介绍，核心目标是什么？',
    '网络安全课程强调哪三个教学维度？',
    '根据课程描述，软件需求工程强调什么？',
])
def test_course_introduction_questions_blocked_without_model(monkeypatch,prompt):
    def forbidden(*a,**k):raise AssertionError('Intro questions must be blocked before model call')
    monkeypatch.setattr('app.services.engineering_goals.model_call',forbidden)
    assert review(TOPIC,SOURCE,{'prompt':prompt})==(False,'QUESTION_INTRO_ONLY')


def test_partial_initial_paper_is_not_persisted(clients,monkeypatch):
    from app.core.db import transaction,insert,one,dump
    with transaction() as db:
        insert(db,'goals',id='alignment-partial',student_id='student',title='软件工程',skills=dump(['a','b']),weekly_minutes=60,due_date='2027-01-01',created_at='2026-12-08')
    monkeypatch.setattr('app.api.goals.graph_snapshot',lambda *a:([{'id':'a','name':'需求','prerequisites':[]},{'id':'b','name':'设计','prerequisites':[]}],'fixture'))
    monkeypatch.setattr('app.api.goals.question_bank',lambda *a:([{'id':'fixture','skill':'a','prompt':'有效测试题','options':['甲','乙'],'answer':'0','explanation':'测试'}],'fixture'))
    monkeypatch.setattr('app.services.public_diagnostic.fill_missing',lambda *a:[])
    response=clients['student'].post('/api/v1/goals/alignment-partial/diagnoses')
    assert response.status_code==409 and response.json()['code']=='DIAGNOSTIC_COVERAGE_GAP'
    with transaction() as db:assert one(db,"SELECT count(*) n FROM diagnoses WHERE goal_id='alignment-partial'")['n']==0
