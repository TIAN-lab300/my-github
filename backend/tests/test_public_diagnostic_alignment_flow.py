from app.services import public_diagnostic


def prepare(monkeypatch,question_valid=True):
    monkeypatch.setattr('app.services.web_evidence.search_status',lambda:{'configured':True})
    monkeypatch.setattr('app.services.web_evidence.search_web',lambda *a,**k:[{'url':'https://icourse163.org/wrong','domain':'icourse163.org'},{'url':'https://icourse163.org/good','domain':'icourse163.org'}])
    monkeypatch.setattr('app.services.web_evidence.fetch_page',lambda url:{'title':'隔离正文','url':url,'body':'需求阶段明确用户需要和验收条件，设计阶段明确系统结构与接口，测试阶段验证规定行为。'})
    calls=[]
    def review(topic,source,question=None):
        calls.append((source['url'],question is not None))
        if question is not None:return question_valid,'passed' if question_valid else 'QUESTION_SKILL_MISMATCH'
        return source['url'].endswith('/good'),'passed' if source['url'].endswith('/good') else 'SOURCE_NOT_RELEVANT'
    monkeypatch.setattr('app.services.diagnostic_alignment.review',review)
    def model(agent,payload,**kwargs):
        assert len(payload['sources'])==1 and payload['sources'][0]['url'].endswith('/good')
        return {'questions':[{'skill_id':'lifecycle','source_index':0,'prompt':'设计阶段用于约定模块数据格式的交付物是什么？','options':['接口契约','课堂签到表','硬件型号清单','招生宣传册'],'answer':0,'explanation':'设计阶段的接口契约规定模块间交换的数据格式。'}]},'fixture'
    monkeypatch.setattr('app.services.engineering_goals.model_call',model)
    return calls


def test_wrong_first_source_is_skipped_then_supported_question_is_returned(monkeypatch):
    calls=prepare(monkeypatch);report={}
    result=public_diagnostic.fill_missing([{'id':'lifecycle','name':'软件生命周期'}],report)
    assert len(result)==1 and result[0]['source']['alignment']=='passed-v1'
    assert result[0]['_evidence']['url'].endswith('/good')
    assert calls==[('https://icourse163.org/wrong',False),('https://icourse163.org/good',False),('https://icourse163.org/good',True)]
    assert 'lifecycle' not in report


def test_rejected_generated_question_is_not_returned_as_evidence(monkeypatch):
    prepare(monkeypatch,False);report={}
    assert public_diagnostic.fill_missing([{'id':'lifecycle','name':'软件生命周期'}],report)==[]
    assert '未通过知识点适配' in report['lifecycle']
