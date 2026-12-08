"""Read-only catalogue-wide gap inventory. Reuse candidates never become automatic links."""
import collections,datetime,html,itertools,json,re,sqlite3
from pathlib import Path
root=Path(__file__).resolve().parents[1];date='20261208'
phases=('diagnostic','practice','retest')
def normalize(value):return re.sub(r'\s+','',value).casefold()
def distinct_phase_coverage(questions):
    by_phase={p:{normalize(q['prompt']) for q in questions if q['phase']==p} for p in phases}
    # Only three slots: test injective matching without materializing a Cartesian product.
    def pick(index,used):
        return index==3 or any(pick(index+1,used|{prompt}) for prompt in by_phase[phases[index]]-used)
    return pick(0,set())
db=sqlite3.connect((root/'backend/data/zhixing.db').as_uri()+'?mode=ro',uri=True);db.row_factory=sqlite3.Row
try:
    db.execute('BEGIN')
    assert db.execute('PRAGMA quick_check').fetchone()[0]=='ok'
    courses=[dict(r) for r in db.execute('SELECT id,name,year,category FROM curriculum_catalog_courses ORDER BY year,id')]
    questions=[dict(r) for r in db.execute("SELECT v.* FROM learning_question_versions v WHERE v.status IN ('published','draft') AND NOT EXISTS (SELECT 1 FROM learning_question_versions newer WHERE newer.question_id=v.question_id AND newer.status!='draft' AND newer.version>v.version)")]
    resources=[dict(r) for r in db.execute("SELECT r.id,r.title,r.status,r.current_version,v.body,v.parse_status FROM resources r JOIN resource_versions v ON v.id=r.current_version AND v.resource_id=r.id WHERE r.scope='school' AND r.status IN ('published','draft')")]
    resource_by_id={r['id']:r for r in resources}
    links=[dict(r) for r in db.execute('SELECT * FROM learning_material_links')]
    draft_units={}
    for path in sorted((root/'output').glob(f'*-teaching-draft-import-{date}.json')):
        manifest=json.loads(path.read_text(encoding='utf-8'))
        for sid,r in manifest['resources'].items():
            current=resource_by_id.get(r['resource_id'])
            if current and current['status']=='draft' and current['current_version']==r['version_id']:
                draft_units[(manifest['course_id'],sid)]=current['id']
    def usable_resource(link):
        r=resource_by_id.get(link['resource_id'])
        return bool(r and r['status']=='published' and r['parse_status']=='ready' and r['body'].strip() and r['current_version']==link['resource_version_id'])
    usable_links=[l for l in links if usable_resource(l)]
    result=[];all_skills=[]
    for course in courses:
        cid=course['id']
        skills=[dict(r) for r in db.execute('SELECT s.id,s.name FROM curriculum_course_skills cs JOIN curriculum_catalog_skills s ON s.id=cs.skill_id WHERE cs.course_id=? ORDER BY s.id',(cid,))]
        chapters={r['id']:dict(r) for r in db.execute('SELECT id,title FROM learning_chapters WHERE course_id=?',(cid,))}
        membership=collections.defaultdict(list)
        for row in db.execute('SELECT skill_id,chapter_id FROM learning_skill_chapters WHERE course_id=?',(cid,)):
            if row['chapter_id'] in chapters:membership[row['skill_id']].append(chapters[row['chapter_id']]['title'])
        for skill in skills:
            sid=skill['id'];local=[q for q in questions if q['course_id']==cid and q['skill_id']==sid]
            published=[q for q in local if q['status']=='published' and (q['phase']!='diagnostic' or q['kind']=='choice')]
            draft=[q for q in local if q['status']=='draft']
            own_links=[l for l in usable_links if l['course_id']==cid and l['skill_id']==sid]
            candidates=[];seen={l['resource_id'] for l in own_links}
            for link in usable_links:
                if link['skill_id']==sid and link['resource_id'] not in seen:
                    r=resource_by_id[link['resource_id']];seen.add(r['id'])
                    candidates.append(dict(resource_id=r['id'],title=r['title'],basis='同一知识点在其他课程已有有效关联',status='published',needs_review=True))
            rid=draft_units.get((cid,sid))
            if rid and rid not in seen:
                r=resource_by_id[rid];seen.add(rid)
                candidates.append(dict(resource_id=rid,title=r['title'],basis='已验证导入清单中的对应草稿',status='draft',needs_review=True))
            normalized_name=normalize(skill['name'])
            if len(normalized_name)>=4:
                for r in resources:
                    if r['id'] not in seen and normalized_name in normalize(r['title']) and r['parse_status']=='ready' and r['body'].strip():
                        seen.add(r['id']);candidates.append(dict(resource_id=r['id'],title=r['title'],basis='标题包含完整知识点名称，尚未确认内容适用性',status=r['status'],needs_review=True))
            existing_phases={q['phase'] for q in published+draft}
            question_reuse=[]
            for q in questions:
                if q['course_id']!=cid and q['skill_id']==sid and q['status']=='published':
                    question_reuse.append(dict(version_id=q['id'],course_id=q['course_id'],phase=q['phase'],basis='同一知识点的其他课程已发布题，需核实许可、适用范围及曝光隔离',needs_review=True))
            row=dict(course_id=cid,course_name=course['name'],skill_id=sid,skill_name=skill['name'],chapters=membership[sid],
                published_materials=len({l['resource_id'] for l in own_links}),material_reuse_candidates=candidates,
                question_counts={p:{'published':sum(q['phase']==p for q in published),'draft':sum(q['phase']==p for q in draft)} for p in phases},
                distinct_three_phase_published=distinct_phase_coverage(published),distinct_three_phase_with_drafts=distinct_phase_coverage(published+draft),
                phases_without_any_question=[p for p in phases if p not in existing_phases],question_reuse_candidates=question_reuse)
            row['action']='已具备目录库存' if own_links and row['distinct_three_phase_published'] else '先复用或复核已有内容' if own_links or published or candidates or draft or question_reuse else '需补充内容'
            all_skills.append(row)
        own=[s for s in all_skills if s['course_id']==cid]
        counts=collections.Counter(s['action'] for s in own)
        result.append(dict(**course,skills=len(skills),chapters=len(chapters),unassigned_skills=sum(not s['chapters'] for s in own),
            published_material_coverage=sum(s['published_materials']>0 for s in own),published_three_phase_coverage=sum(s['distinct_three_phase_published'] for s in own),
            existing_content_to_review=counts['先复用或复核已有内容'],new_content_needed=counts['需补充内容']))
    report=dict(created_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),read_only=True,database_quick_check='ok',
        definition='课程-知识点维度的目录库存盘点；不是学生可答性、学习掌握度、内容准确性或许可已核准的结论。草稿与候选不得计为正式覆盖。',
        reuse_policy='只报告明确身份或完整名称候选，不创建关联，不复制题目，不发布，不调用模型。三阶段覆盖要求题干不同；不代表语义等价题已排除。',
        course_count=len(result),course_skill_pairs=len(all_skills),courses=result,skills=all_skills,
        totals={k:sum(c[k] for c in result) for k in ('unassigned_skills','published_material_coverage','published_three_phase_coverage','existing_content_to_review','new_content_needed')})
finally:db.close()
out=root/f'output/course-content-inventory-{date}.json';out.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
e=html.escape;rows=[]
for c in result:
    detail=[]
    for s in (s for s in all_skills if s['course_id']==c['id']):
        phase_info='；'.join({'diagnostic':'初测','practice':'练习','retest':'重测'}[p]+f'：发布{v["published"]}/草稿{v["draft"]}' for p,v in s['question_counts'].items())
        candidates=''.join(f'<li>{e(v["title"])}（{e(v["status"])}）· {e(v["basis"])}<br><small>{e(v["resource_id"])}</small></li>' for v in s['material_reuse_candidates'])
        detail.append(f'<section><h3>{e(s["skill_name"])}</h3><p>{e(" / ".join(s["chapters"]) or "未归属章节")} · {e(s["action"])}</p><p>已关联有效公开资料：{s["published_materials"]}份；{e(phase_info)}</p><p>三阶段不同题干：发布库存{"齐备" if s["distinct_three_phase_published"] else "不足"}；计入草稿后{"齐备" if s["distinct_three_phase_with_drafts"] else "仍不足"}</p><ul>{candidates}</ul></section>')
    rows.append(f'<article data-search="{e(c["name"],quote=True)}"><h2>{e(c["name"])}</h2><p>{c["skills"]}知识点 · {c["chapters"]}章节 · 已发布资料覆盖{c["published_material_coverage"]} · 已发布三阶段题覆盖{c["published_three_phase_coverage"]}</p><p>先复核/复用：{c["existing_content_to_review"]}；需补内容：{c["new_content_needed"]}</p><details><summary>展开知识点、草稿和复用候选</summary>{"".join(detail)}</details></article>')
doc='''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>课程内容批量盘点</title><style>body{font:16px/1.7 system-ui;margin:0;background:#f4f7f6;color:#193b36}main{max-width:1100px;margin:auto;padding:20px}article,header{background:white;border:1px solid #d9e5e1;border-radius:12px;padding:20px;margin-bottom:16px}section{border-top:1px solid #ddd;padding:10px 0}p,li,summary,small{overflow-wrap:anywhere}.warning{background:#fff4d8;padding:12px}summary{cursor:pointer;font-weight:600}input{box-sizing:border-box;width:100%;padding:12px;font:inherit;border:1px solid #abc;border-radius:6px}[hidden]{display:none}@media(max-width:600px){main{padding:10px}article,header{padding:12px}}</style><main><header><h1>课程内容批量盘点</h1><p>2026-12-08 · '''+str(len(result))+'门课程 · '+str(len(all_skills))+'''个课程知识点组合</p><p class="warning">只读盘点，未修改正式数据。草稿、标题匹配和跨课程复用候选都需审核；尚未计入正式覆盖。目录有题不保证某个学生当前可答，仍受权限、先修及已见题规则影响。</p><label for="search">按课程名称筛选</label><input id="search" placeholder="例如：数据结构"><p id="count" aria-live="polite"></p></header>'''+''.join(rows)+'''</main><script>const input=document.querySelector('#search'),cards=[...document.querySelectorAll('article')];function filter(){let n=0;for(const card of cards){card.hidden=!card.dataset.search.toLowerCase().includes(input.value.trim().toLowerCase());if(!card.hidden)n++;}document.querySelector('#count').textContent='当前显示 '+n+' 门课程';}input.addEventListener('input',filter);filter();</script></html>'''
(root/f'output/course-content-inventory-{date}.html').write_text(doc,encoding='utf-8')
print(json.dumps({'courses':len(result),'course_skill_pairs':len(all_skills),'totals':report['totals']},ensure_ascii=True))
