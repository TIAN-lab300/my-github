"""Current draft progress index, linked to review artifacts and actual verified totals."""
import html,json
from pathlib import Path
root=Path(__file__).resolve().parents[1];e=html.escape
audit=json.loads((root/'output/teaching-draft-batch-rollout-audit-20261208.json').read_text(encoding='utf-8'))
inventory=json.loads((root/'output/course-content-inventory-20261208.json').read_text(encoding='utf-8'))
names={c['id']:c['name'] for c in inventory['courses']}
cards=[]
for c in audit['courses']:
    prefix=c['prefix'];package=json.loads((root/f'output/{prefix}-complete-teaching-drafts-20261208.json').read_text(encoding='utf-8'))
    document=f'{prefix}-teaching-review-document-20261208.html'
    assert (root/'output'/document).exists()
    scope=package.get('coverage_scope','本批覆盖该课程当前目录知识点；内容仍为入门导学草稿，不代表完整教材。')
    cards.append(f'<article><h2>{e(names[c["course_id"]])}</h2><p>{c["skills"]}份导学 · {c["current_question_drafts"]}道现行题 · 模型通过{c["model_review_passed"]}道</p><p>{e(scope)}</p><p>已停用旧题版本：{c["old_disabled_versions"]}；学生草稿隔离已检查。</p><a href="{e(document,quote=True)}">审阅正文、题目、答案及模型意见</a></article>')
doc='''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>课程草稿审阅总览</title><style>body{font:16px/1.8 system-ui;margin:0;background:#f4f7f6;color:#193b36}main{max-width:1100px;margin:auto;padding:20px}.grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px}article,header{background:white;border:1px solid #d9e5e1;border-radius:12px;padding:20px}header{margin-bottom:20px}.warning{background:#fff4d8;padding:12px}p,h2,a{overflow-wrap:anywhere}a{color:#176653}@media(max-width:1000px){.grid{grid-template-columns:repeat(2,minmax(0,1fr))}}@media(max-width:650px){main{padding:10px}.grid{grid-template-columns:1fr}article,header{padding:12px}}</style><main><header><h1>课程草稿审阅总览</h1><p>2026-12-08 · '''+str(len(cards))+'门课程参与草稿整理 · '+str(audit['total_units'])+'份导学 · '+str(audit['total_current_question_drafts'])+'''道现行题</p><p class="warning">仅供管理员审阅，子页面含参考答案。所有新增内容均为未发布草稿；模型通过不等于专业人工复核、许可确认、难度标定或学校大纲核准。部分课程只整理了首章，范围逐卡说明。本页无发布接口。</p><p><a href="course-content-workboard-20261208.html">后续批次与复用清单</a> · <a href="course-content-inventory-20261208.html">全量库存盘点</a></p></header><div class="grid">'''+''.join(cards)+'</div></main></html>'
(root/'output/course-draft-review-index-20261208.html').write_text(doc,encoding='utf-8')
print(json.dumps({'course_cards':len(cards),'units':audit['total_units'],'current_question_drafts':audit['total_current_question_drafts'],'published':False}))
