"""Plan remaining empty chapters across courses. No content generation or database writes."""
import collections,json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
inventory=json.loads((root/'output/course-content-inventory-20261208.json').read_text(encoding='utf-8'))
course_order={c['id']:i for i,c in enumerate(inventory['courses'])}
groups=collections.OrderedDict()
for skill in inventory['skills']:
    if skill['action']!='需补充内容':continue
    # A completely empty slot needs original content; partial existing content stays on the reuse/review list.
    assert not skill['published_materials'] and not skill['material_reuse_candidates']
    assert all(sum(v.values())==0 for v in skill['question_counts'].values())
    key=(skill['course_id'],skill['chapters'][0] if skill['chapters'] else '未归属章节')
    groups.setdefault(key,[]).append(skill)
by_course=collections.OrderedDict()
for (cid,chapter),skills in groups.items():by_course.setdefault(cid,[]).append((chapter,skills))
waiting=collections.deque(sorted(by_course,key=lambda cid:course_order[cid]));batches=[];covered=[]
while waiting:
    chosen=[]
    for _ in range(min(3,len(waiting))):
        cid=waiting.popleft();chapter,skills=by_course[cid].pop(0)
        chosen.append(dict(course_id=cid,course_name=skills[0]['course_name'],chapter=chapter,skill_ids=[s['skill_id'] for s in skills],skills=[s['skill_name'] for s in skills]))
        covered.extend((cid,s['skill_id']) for s in skills)
        if by_course[cid]:waiting.append(cid)
    assert len({c['course_id'] for c in chosen})==len(chosen)
    units=sum(len(c['skill_ids']) for c in chosen)
    batches.append(dict(batch_number=len(batches)+1,chapters=chosen,original_units_needed=units,three_phase_questions_needed=3*units,status='待整理，尚未生成或发布'))
expected={(s['course_id'],s['skill_id']) for s in inventory['skills'] if s['action']=='需补充内容'}
assert len(covered)==len(set(covered)) and set(covered)==expected
review=[dict(course_id=s['course_id'],course_name=s['course_name'],skill_id=s['skill_id'],skill_name=s['skill_name'],published_materials=s['published_materials'],question_counts=s['question_counts'],resource_candidates=s['material_reuse_candidates'],question_candidates=s['question_reuse_candidates']) for s in inventory['skills'] if s['action']=='先复用或复核已有内容']
report=dict(scope='跨课程按章节分批；先复用，后补缺；每批最多三门课程各一章。',inventory_created_at=inventory['created_at'],pending_batches=batches,existing_content_review_queue=review,original_units_needed=len(expected),three_phase_questions_needed=3*len(expected),formal_data_modified=False,published=False,note='这是后续工作量清单，不代表已经完成。每批执行前需重新核对库存；人工审核、许可核查、语义重复及学生实际可答性仍需独立验收。')
(root/'output/course-content-batch-plan-20261208.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'remaining_batches':len(batches),'empty_units':len(expected),'reuse_or_review_units':len(review),'published':False}))
