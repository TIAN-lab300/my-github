"""Generic review artifact: actual model states, no publication controls or certification."""
import argparse,collections,html,json,sqlite3
from pathlib import Path
root=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser();parser.add_argument('--prefix',required=True);args=parser.parse_args()
assert args.prefix.replace('-','').isalnum()
prefix=args.prefix
def read(suffix):return json.loads((root/f'output/{prefix}-{suffix}-20261208.json').read_text(encoding='utf-8'))
package=read('complete-teaching-drafts');manifest=read('teaching-draft-import');reviews=read('teaching-review')
assert manifest['course_id']==package['course_id']
e=html.escape;counts=collections.Counter();sections=[]
labels={'passed':'模型通过，仍待人工审核','failed':'模型提出异议，待人工核对','unavailable':'审查不可用，禁止据此发布','pending':'尚未审查'}
phases={'diagnostic':'初测','practice':'练习','retest':'重测'}
for unit in package['units']:
    questions=[]
    for q in unit['questions']:
        key=unit['skill_id']+':'+q['phase'];review=reviews['reviews'].get(key,{'status':'pending'})
        if 'question_version_id' in review:assert review['question_version_id']==manifest['questions'][key]['version_id']
        status=review['status'];counts[status]+=1
        options=''.join('<li>'+e(o)+'</li>' for o in q['options'])
        issues=''.join('<li>'+e(i)+'</li>' for i in review.get('issues',[]))
        questions.append(f'<details><summary>{phases[q["phase"]]} · {e(q["prompt"])}</summary><ol type="A">{options}</ol><p><strong>参考答案：</strong>{chr(65+q["answer"])} · {e(q["explanation"])}</p><p class="status">{labels[status]}</p><ul>{issues}</ul><p>{e(review.get("error_code",""))}</p></details>')
    sections.append(f'<article id="{e(unit["skill_id"])}"><h2>{e(unit["title"])}</h2><p>{e(unit["skill_id"])}</p><p class="body">{e(unit["body"])}</p><a href="{e(unit["source_url"],quote=True)}" target="_blank" rel="noopener noreferrer">补充阅读参考</a>{"".join(questions)}</article>')
with sqlite3.connect((root/'backend/data/zhixing.db').as_uri()+'?mode=ro',uri=True) as db:
    assert db.execute('PRAGMA quick_check').fetchone()[0]=='ok'
    for item in manifest['questions'].values():assert db.execute('SELECT status FROM learning_question_versions WHERE id=?',(item['version_id'],)).fetchone()[0]=='draft'
    for item in manifest['resources'].values():assert db.execute('SELECT status FROM resources WHERE id=?',(item['resource_id'],)).fetchone()[0]=='draft'
summary=dict(course_id=package['course_id'],units=len(package['units']),current_questions=sum(counts.values()),review_counts=dict(counts),published=False,publish_calls=0,human_review_complete=False,all_current_content_draft=True,database_quick_check='ok')
nav=''.join(f'<a href="#{e(u["skill_id"])}">{e(u["title"])}</a>' for u in package['units'])
label=e(package['course_label']);stats=' · '.join(labels[s]+f' {n}道' for s,n in counts.items())
if package.get('coverage_scope'):stats=package['coverage_scope']+' '+stats
document='''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'''+label+'''导学草稿审阅</title><style>body{font:16px/1.8 system-ui,"Microsoft YaHei",sans-serif;margin:0;background:#f4f7f6;color:#193b36}main{max-width:1000px;margin:auto;padding:20px}article,header{background:white;border:1px solid #d9e5e1;border-radius:12px;padding:20px;margin-bottom:20px}.body{white-space:pre-wrap}summary{cursor:pointer;font-weight:600}details{border-top:1px solid #ddd;padding:12px}p,li,summary{overflow-wrap:anywhere}.warning{background:#fff4d8;padding:12px}nav{display:flex;flex-wrap:wrap;gap:8px}nav a{background:#e5f1eb;padding:6px 10px;border-radius:6px}a{color:#176653}.status{font-weight:600}@media(max-width:600px){main{padding:10px}article,header{padding:12px}}</style><main><header><h1>'''+label+f'''导学草稿集中审阅</h1><p class="warning">仅供管理员复核，含参考答案。全部内容仍为草稿，未发布。模型通过不等于人工审核；模型异议可能误判，应逐项核实。本文是入门导学草稿，不是完整学校教材，不代表校方大纲核准。本文档不调用发布接口。</p><p>2026-12-08 · {summary['units']}份导学 · {summary['current_questions']}道现行题</p><p>{e(stats)}</p><nav>'''+nav+'</nav></header>'+''.join(sections)+'</main></html>'
(root/f'output/{prefix}-teaching-review-document-20261208.html').write_text(document,encoding='utf-8')
(root/f'output/{prefix}-teaching-review-summary-20261208.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(summary,ensure_ascii=False))
