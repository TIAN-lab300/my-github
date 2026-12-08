"""Render current C drafts and actual review outcomes without claiming approval."""
import json,html,collections,sqlite3
from pathlib import Path
root=Path(__file__).resolve().parents[1]
def read(name):return json.loads((root/f'output/{name}-20261208.json').read_text(encoding='utf-8'))
package=read('c-complete-teaching-drafts');manifest=read('c-teaching-draft-import');reviews=read('c-teaching-review');e=html.escape
counts=collections.Counter();sections=[]
labels={'passed':'模型通过，仍待人工审核','failed':'模型提出异议，待人工核对','unavailable':'模型审查不可用','pending':'尚未审查'}
for unit in package['units']:
    items=[]
    for q in unit['questions']:
        key=unit['skill_id']+':'+q['phase'];review=reviews['reviews'].get(key,{'status':'pending'})
        if 'question_version_id' in review:assert review['question_version_id']==manifest['questions'][key]['version_id']
        status=review['status'];counts[status]+=1
        options=''.join('<li>'+e(o)+'</li>' for o in q['options'])
        issues=''.join('<li>'+e(i)+'</li>' for i in review.get('issues',[]))
        items.append(f'<details><summary>{e(q["phase"])} · {e(q["prompt"])}</summary><ol type="A">{options}</ol><p>参考答案：{chr(65+q["answer"])} · {e(q["explanation"])}</p><p><strong>{labels[status]}</strong></p><ul>{issues}</ul><p>{e(review.get("error_code",""))}</p></details>')
    sections.append(f'<article><h2>{e(unit["title"])}</h2><p>{e(unit["skill_id"])}</p><p class="body">{e(unit["body"])}</p><a href="{e(unit["source_url"],quote=True)}">技术参考</a>{"".join(items)}</article>')
with sqlite3.connect((root/'backend/data/zhixing.db').as_uri()+'?mode=ro',uri=True) as db:
    assert db.execute('PRAGMA quick_check').fetchone()[0]=='ok'
    for item in manifest['questions'].values():assert db.execute('SELECT status FROM learning_question_versions WHERE id=?',(item['version_id'],)).fetchone()[0]=='draft'
    for item in manifest['resources'].values():assert db.execute('SELECT status FROM resources WHERE id=?',(item['resource_id'],)).fetchone()[0]=='draft'
summary=dict(course_id=package['course_id'],units=12,current_questions=36,review_counts=dict(counts),published=False,human_review_complete=False,all_current_content_draft=True,database_quick_check='ok',compiler_execution_verified=False,
    follow_up=[f'现行题仍有{counts["failed"]}道模型异议、{counts["unavailable"]}道审查不可用；历史格式异常及旧题异议保留。','正文、题目仍需专业人工审核；未完成编译器运行验收。'],
    technical_triage_scope='以下为历史审查问题的核查记录，具体原回复及旧题版本保存在审查历史和修订记录中，不代表现行题仍被拒绝。',
    technical_triage=[{'key':'public-C01-K002:practice','agent_assessment':'C17整数除法后再转换为double；模型引入非标准扩展的异议不改变给定标准下答案。此判断不替代人工审核。','source':'https://en.cppreference.com/w/c/language/operator_arithmetic.html'},
    {'key':'public-C01-K009:diagnostic','agent_assessment':'解引用指向对象的有效指针得到指代对象的左值；模型把*p一概视为右值的异议需要纠正，此判断不替代人工审核。','source':'https://en.cppreference.com/w/c/language/operator_member_access.html'},
    {'key':'public-C01-K011:practice','agent_assessment':'malloc(0)与malloc(1/2)重复，可改善干扰项；不能采纳模型关于sizeof(int)必大于1的跨平台断言。','source':'https://en.cppreference.com/w/c/memory/malloc.html'}])
document='''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>C语言导学草稿审阅</title><style>body{font:16px/1.8 system-ui;margin:0;background:#f4f7f6;color:#193b36}main{max-width:1000px;margin:auto;padding:20px}article,header{background:white;border:1px solid #d9e5e1;border-radius:12px;padding:20px;margin-bottom:20px}.body{white-space:pre-wrap}summary{cursor:pointer;font-weight:600}details{border-top:1px solid #ddd;padding:12px}p,li,summary{overflow-wrap:anywhere}.warning{background:#fff4d8;padding:12px}@media(max-width:600px){main{padding:10px}article,header{padding:12px}}</style><main><header><h1>C语言导学草稿集中审阅</h1><p class="warning">仅供管理员复核，含答案。全部资料及题目仍为草稿，禁止作为已发布教学内容。模型通过不等于人工审核；模型异议也可能误判，应对照C17规则核实。未执行编译器验收，不宣称完整教材或校方大纲核准。</p><p>2026-12-08 · 12份导学 · 36道现行题</p><p>审查统计：'''+e(json.dumps(dict(counts),ensure_ascii=False))+'</p></header>'+''.join(sections)+'</main></html>'
(root/'output/c-teaching-review-document-20261208.html').write_text(document,encoding='utf-8')
(root/'output/c-teaching-review-summary-20261208.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(summary,ensure_ascii=False))
