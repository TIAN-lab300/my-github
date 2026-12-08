import json,html
from pathlib import Path
root=Path(__file__).resolve().parents[1]
package=json.loads((root/'output/cpp-complete-teaching-drafts-20261208.json').read_text(encoding='utf-8'))
reviews=json.loads((root/'output/cpp-teaching-review-20261208.json').read_text(encoding='utf-8'))
manifest=json.loads((root/'output/cpp-teaching-draft-import-20261208.json').read_text(encoding='utf-8'))
assert len(reviews['reviews'])==36
assert all(v['status']=='passed' for v in reviews['reviews'].values())
e=html.escape;sections=[]
phases={'diagnostic':'初测','practice':'练习','retest':'重测'}
for unit in package['units']:
    questions=[]
    for q in unit['questions']:
        key=unit['skill_id']+':'+q['phase']
        assert reviews['reviews'][key]['question_version_id']==manifest['questions'][key]['version_id']
        options=''.join(f'<li>{e(option)}</li>' for option in q['options'])
        questions.append(f'<details><summary>{phases[q["phase"]]}：{e(q["prompt"])}</summary><ol type="A">{options}</ol><p><b>参考答案：</b>{chr(65+q["answer"])} · {e(q["options"][q["answer"]])}</p><p>{e(q["explanation"])}</p><p class="note">模型审查通过 · 人工审核未完成 · 题目仍为草稿</p></details>')
    sections.append(f'<article id="{e(unit["skill_id"])}"><h2>{e(unit["title"])}</h2><p class="note">{e(unit["skill_id"])}</p><p class="body">{e(unit["body"])}</p><p><a href="{e(unit["source_url"],quote=True)}" target="_blank" rel="noopener noreferrer">技术参考来源</a></p>{"".join(questions)}</article>')
nav=''.join(f'<a href="#{e(u["skill_id"])}">{e(u["title"])}</a>' for u in package['units'])
document='''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>C++导学草稿集中审阅</title><style>body{font:16px/1.8 system-ui,"Microsoft YaHei",sans-serif;margin:0;background:#f4f7f6;color:#193b36}main{max-width:1000px;margin:auto;padding:24px}article,header{background:white;border:1px solid #d9e5e1;border-radius:12px;padding:24px;margin:20px 0}.warning{background:#fff4d8;padding:16px;border-radius:8px}.body{white-space:pre-wrap}details{padding:12px;border-top:1px solid #d9e5e1}summary{cursor:pointer;font-weight:600}.note{font-size:14px;color:#526b66}nav{display:flex;flex-wrap:wrap;gap:8px}nav a{padding:6px 10px;background:#e5f1eb;border-radius:6px}a{color:#176653}li{overflow-wrap:anywhere}@media(max-width:600px){main{padding:12px}article,header{padding:16px}}@media print{nav{display:none}article{break-inside:avoid}}</style><main><header><h1>C++导学草稿集中审阅</h1><p>12个导学单元 · 36道题目 · 8道题经过修订 · 2026-12-08</p><p class="warning">仅供管理员审阅，含参考答案。所有正文与题目均未发布。36道现行题的模型审查通过，不等于人工确认、难度标定或代码编译运行验收通过。正文为入门导学草稿，不是完整学校教材。本文档不连接发布接口。</p><nav>'''+nav+'</nav></header>'+''.join(sections)+'</main></html>'
path=root/'output/cpp-teaching-review-document-20261208.html';path.write_text(document,encoding='utf-8')
report={'current_drafts':36,'model_review_passed':36,'human_review_complete':False,'published':False,'revised_questions':8,'current_review_ids_match_import_manifest':True,'review_document':path.name}
(root/'output/cpp-teaching-review-summary-20261208.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False))
