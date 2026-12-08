"""Build project diagnostic questions from publicly readable course references."""
from fastapi import HTTPException
import httpx

from app.services import engineering_goals, web_evidence
from app.services.path_daily_study import validated_questions


def fill_missing(nodes, report=None):
    if report is None:
        report={}
    if not nodes:
        return []
    if not web_evidence.search_status()['configured']:
        report.update((node['id'],'联网搜索未配置') for node in nodes)
        return []
    import re
    from concurrent.futures import ThreadPoolExecutor
    topics=[{'id':node['id'],'name':node['name']} for node in nodes[:12]]
    report.update((node['id'],'本次超出联网诊断数量上限') for node in nodes[12:])

    def find_reference(topic):
        from app.services.diagnostic_alignment import review
        keywords=re.sub(r'^(实现|添加|集成|支持|完成)\s*','',topic['name']).replace('功能','').strip() or topic['name']
        keywords=keywords[:150]
        status='未找到公开资料'
        seen=set()
        reviewed=0
        # Prefer public teaching platforms, then fall back to the wider public web.
        for domain in ('icourse163.org','xuetangx.com','higher.smartedu.cn','ocw.mit.edu',None):
            prefix=('site:'+domain+' ') if domain else ''
            try:
                records=web_evidence.search_web(prefix+keywords,timeout=60.0)
            except web_evidence.SearchProviderError as exc:
                status=str(exc)
                if exc.status in (401,403,429):
                    return None,status
                continue
            except httpx.TimeoutException:
                status='联网搜索请求超时（60 秒）'
                continue
            except (ValueError,OSError,httpx.HTTPError):
                status='联网搜索连接失败或响应格式异常'
                continue
            if domain:
                records=[item for item in records if item['domain']==domain or item['domain'].endswith('.'+domain)]
            for source in records[:2]:
                if source['url'] in seen:continue
                seen.add(source['url'])
                try:
                    page=web_evidence.fetch_page(source['url'])
                except (ValueError,OSError,httpx.HTTPError):
                    status='找到链接，但无法读取网页正文'
                    continue
                body=page['body']
                terms=re.findall(r'[A-Za-z][A-Za-z0-9+]*|[一-鿿]{2,5}',keywords)
                paragraphs=[line.strip() for line in body.splitlines() if len(line.strip())>=20]
                paragraphs.sort(key=lambda line:sum(term.lower() in line.lower() for term in terms),reverse=True)
                excerpt=('\n'.join(paragraphs) or body)[:2200]
                candidate={'skill_id':topic['id'],'title':page['title'],'url':page['url'],'excerpt':excerpt,
                        'provider':source.get('provider','web_search')}
                reviewed+=1
                accepted,reason=review(topic,candidate)
                if accepted:return candidate,None
                status=reason
                if reason in ('ALIGNMENT_REVIEW_UNAVAILABLE','ALIGNMENT_REVIEW_INVALID'):return None,reason
                if reviewed>=3:return None,status
        return None,status

    with ThreadPoolExecutor(max_workers=3) as executor:
        references=list(executor.map(find_reference,topics))
    evidence=[]
    for topic,(source,error) in zip(topics,references):
        if source:
            evidence.append(source)
            report[topic['id']]='已读到资料，但模型未返回符合要求的题目'
        else:
            report[topic['id']]=alignment_message(error)
    if not evidence:
        return []
    try:
        response,_=engineering_goals.model_call('ProjectDiagnosticQuiz',{
            'topics':topics,'sources':evidence,
            'instruction':'仅依据 sources 中 skill_id 相同的实质教学正文给每个有足够依据的任务生成一道直接考查知识点的单选理解题。禁止课程介绍、宣传、教学目标或教学维度记忆题，禁止跨课程错配和场景混杂。实操目标只能形成相关理解证据。跳过无依据的任务。返回 questions 数组，每项含 skill_id、source_index（从0开始）、prompt、4个不同的 options、answer（正确选项下标0至3）和 explanation。'})
    except HTTPException as exc:
        detail=exc.detail if isinstance(exc.detail,dict) else {}
        reason={'MODEL_TIMEOUT':'出题模型超时','MODEL_KEY_MISSING':'出题模型未启用或未加载密钥',
                'MODEL_QUALITY_REQUIRED':'出题模型尚未完成激活'}.get(detail.get('code'),'出题模型请求失败')
        for source in evidence:report[source['skill_id']]=reason
        return []
    candidates=response.get('questions') if isinstance(response,dict) else None
    if not isinstance(candidates,list):
        return []
    allowed={topic['id'] for topic in topics}
    used=set()
    questions=[]
    for item in candidates[:24]:
        if not isinstance(item,dict):
            continue
        skill=item.get('skill_id')
        index=item.get('source_index')
        if not isinstance(skill,str) or skill not in allowed or skill in used or type(index) is not int or not 0<=index<len(evidence):
            continue
        try:
            question=validated_questions([item],skill,count=1)[0]
        except HTTPException:
            continue
        source=evidence[index]
        if source['skill_id']!=skill:
            continue
        from app.services.diagnostic_alignment import review
        accepted,reason=review(next(t for t in topics if t['id']==skill),source,question)
        if not accepted:
            report[skill]=alignment_message(reason)
            continue
        question['source']={'kind':'public_reference','title':source['title'],'url':source['url'],'review':'pending'}
        question['source']['alignment']='passed-v1'
        question['_evidence']=source
        questions.append(question)
        used.add(skill)
        report.pop(skill,None)
    return questions


def alignment_message(code):
    return {
        'SOURCE_NOT_RELEVANT':'已找到资料，但内容与该知识点不匹配',
        'SOURCE_INTRO_ONLY':'资料只有课程介绍或宣传，缺少可用于诊断的教学正文',
        'SOURCE_SUPPORT_NOT_VERIFIED':'审查引用未能在正文中核实，不能作为出题依据',
        'QUESTION_INTRO_ONLY':'生成题只考查课程介绍，不能用于知识点诊断',
        'QUESTION_SKILL_MISMATCH':'题目未通过知识点适配、场景或答案审查',
        'ALIGNMENT_REVIEW_UNAVAILABLE':'诊断适配审查暂不可用，请稍后重试或联系管理员',
        'ALIGNMENT_REVIEW_INVALID':'诊断适配审查回复格式无效，请稍后重试或联系管理员',
    }.get(code,code)
