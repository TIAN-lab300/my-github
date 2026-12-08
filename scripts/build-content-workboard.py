"""Readable local workboard from verified inventory; no database or publish writes."""
import html,json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
p=json.loads((root/'output/course-content-batch-plan-20261208.json').read_text(encoding='utf-8'));e=html.escape
review=[]
for item in p['existing_content_review_queue']:
    candidates=''.join('<li>'+e(c['title'])+' · '+e(c['basis'])+' · '+e(c['status'])+'</li>' for c in item['resource_candidates'])
    counts='；'.join({'diagnostic':'初测','practice':'练习','retest':'重测'}[phase]+f' 发布{v["published"]} / 草稿{v["draft"]}' for phase,v in item['question_counts'].items())
    review.append(f'<article><h3>{e(item["course_name"])} · {e(item["skill_name"])}</h3><p>{e(counts)}</p><p>已关联公开资料 {item["published_materials"]} 份</p><ul>{candidates}</ul><p>核对内容适用性、来源许可、版本和知识点归属后，再决定复用；本页不执行关联或发布。</p></article>')
batches=[]
for batch in p['pending_batches']:
    chapters=''.join('<li>'+e(c['course_name'])+' / '+e(c['chapter'])+'：'+e('、'.join(c['skills']))+'</li>' for c in batch['chapters'])
    batches.append(f'<article><h3>待整理批次 {batch["batch_number"]}</h3><p>{batch["original_units_needed"]}份导学、{batch["three_phase_questions_needed"]}道三阶段题的缺口</p><ul>{chapters}</ul></article>')
doc='''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>课程内容工作清单</title><style>body{font:16px/1.7 system-ui;background:#f4f7f6;color:#193b36;margin:0}main{max-width:1000px;margin:auto;padding:20px}article,header{background:white;border:1px solid #d9e5e1;padding:20px;border-radius:12px;margin-bottom:16px}p,li{overflow-wrap:anywhere}summary{cursor:pointer;font-weight:700}.warning{background:#fff4d8;padding:12px}@media(max-width:600px){main{padding:10px}article,header{padding:12px}}</style><main><header><h1>课程内容工作清单</h1><p class="warning">只读工作清单。候选不等于可用内容，模型通过不等于人工审核。待整理批次尚未完成，未发布。</p><p>优先复用或复核 '''+str(len(review))+' 个知识点；其余 '+str(p['original_units_needed'])+' 个完全缺失位置分为 '+str(len(batches))+''' 个批次。</p><a href="course-content-inventory-20261208.html">查看完整库存盘点</a></header><details open><summary>先复用或复核已有内容</summary>'''+''.join(review)+'</details><details><summary>后续缺口批次</summary>'+''.join(batches)+'</details></main></html>'
assert len(review)==len(p['existing_content_review_queue']) and len(batches)==len(p['pending_batches'])
(root/'output/course-content-workboard-20261208.html').write_text(doc,encoding='utf-8')
print(json.dumps({'review_items':len(review),'pending_batches':len(batches),'database_modified':False}))
