"""Version the prerequisites against the current chapter assignments."""
import hashlib
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from app.core.db import DATA, dump, insert, now, one, rows, run, transaction
from app.services.curriculum_structure import topological_order

backup = DATA / ('before-prerequisites-' + datetime.now().strftime('%Y%m%d-%H%M%S') + '.db')
with sqlite3.connect(DATA / 'zhixing.db') as source, sqlite3.connect(backup) as target:
    source.backup(target)

with transaction() as db:
    active = one(db, 'SELECT id FROM curriculum_relation_versions WHERE active=1')['id']
    tables = {tier: f'curriculum_{tier}_prerequisites' for tier in ('course', 'chapter', 'skill')}
    edges = {tier: rows(db, f'SELECT before_id,after_id,kind,reason FROM {table} WHERE version_id=:v ORDER BY before_id,after_id',v=active) for tier, table in tables.items()}
    chapters = rows(db, '''SELECT h.id,h.course_id,h.title FROM learning_chapters h
        WHERE EXISTS (SELECT 1 FROM learning_skill_chapters s WHERE s.chapter_id=h.id)
        ORDER BY h.course_id,h.position''')
    nodes = {'chapter': {x['id'] for x in chapters},
             'course': {x['id'] for x in rows(db,'SELECT id FROM curriculum_catalog_courses')},
             'skill': {x['id'] for x in rows(db,'SELECT id FROM curriculum_catalog_skills')}}
    edges['chapter'] = [e for e in edges['chapter'] if {e['before_id'],e['after_id']}<=nodes['chapter']]
    skipped = []
    def add(tier, before, after, reason):
        if before==after or any((e['before_id'],e['after_id'])==(before,after) for e in edges[tier]):
            return
        edge = dict(before_id=before,after_id=after,kind='recommended',reason=reason)
        try: topological_order(nodes[tier],edges[tier]+[edge])
        except ValueError as exc:
            skipped.append((tier,before,after,str(exc)))
            return
        edges[tier].append(edge)

    add('course','public-C01','public-C03','先熟悉数组、指针和函数，再实现线性表和树。')
    add('course','public-C03','public-C12','树、栈与图算法有助于实现语法分析器和分析中间表示。')
    add('course','public-C09','public-C10','指令、中断与存储层次有助于理解进程切换及内存管理。')
    add('course','public-C19','public-C21','先熟悉监督学习、训练和评估，再学习神经网络。')
    for before,after,reason in [
        ('public-C10-K002','public-C10-LX-K07','先理解进程、线程与调度，再对照 Linux 的实现。'),
        ('public-C10-K006','public-C10-LX-K08','先理解分页和地址空间，再阅读 Linux 内存管理。'),
        ('public-C10-K008','public-C10-LX-K09','先理解目录和文件分配，再阅读 Linux 文件系统。'),
        ('public-C10-LX-K09','public-C10-LX-K10','先了解具体文件系统，再理解 VFS 如何统一接口。'),
        ('public-C04-K013','public-C04-LX-K10','先认识运算与代数系统，再判断群和环。'),
        ('public-C04-K006','public-C04-LX-K11','先理解偏序，再学习格的上确界和下确界。'),
        ('public-C12-K009','public-C12-LX-K09','先读懂中间表示，再理解目标代码生成。'),
    ]:
        add('skill',before,after,reason)

    chapter_of={r['skill_id']:r['chapter_id'] for r in rows(db,'SELECT skill_id,chapter_id FROM learning_skill_chapters')}
    chapter_titles={r['id']:r['title'] for r in chapters}
    for edge in edges['skill']:
        before,after=(chapter_of.get(edge[k]) for k in ('before_id','after_id'))
        if before and after:
            add('chapter',before,after,'根据章内知识点先修推导。'+edge['reason'])
    ordered_courses={'public-C01','public-C03','public-C04','public-C06','public-C08','public-C10','public-C11','public-C12','public-C19','lexue-course-17141','lexue-course-18393'}
    for course in sorted(ordered_courses):
        sequence=[h['id'] for h in chapters if h['course_id']==course and '-LX-CH' in h['id']]
        for before,after in zip(sequence,sequence[1:]):
            add('chapter',before,after,f'课件建议学习顺序：{chapter_titles[before]} → {chapter_titles[after]}。')
    for tier in tables:
        edges[tier].sort(key=lambda e:(e['before_id'],e['after_id']))
        topological_order(nodes[tier],edges[tier])

    external=rows(db,'SELECT course_id,name,kind,reason FROM curriculum_external_requirements WHERE version_id=:v ORDER BY course_id,name',v=active)
    digest=hashlib.sha256(dump({'edges':edges,'external':external}).encode()).hexdigest()
    version='curriculum-lexue-'+digest[:16]
    if not one(db,'SELECT id FROM curriculum_relation_versions WHERE id=:i',i=version):
        insert(db,'curriculum_relation_versions',id=version,payload_hash=digest,basis='课件讲次与知识依赖整理，未获学校大纲核准。既有知识点约束保留，新增边为建议。',created_at=now())
        for tier,table in tables.items():
            for edge in edges[tier]:insert(db,table,version_id=version,**edge)
        for item in external:insert(db,'curriculum_external_requirements',version_id=version,**item)
    run(db,'UPDATE curriculum_relation_versions SET active=0 WHERE active=1')
    run(db,'UPDATE curriculum_relation_versions SET active=1 WHERE id=:i',i=version)
    assert not db.exec_driver_sql('PRAGMA foreign_key_check').fetchall()
print(version,{tier:len(items) for tier,items in edges.items()},'skipped',len(skipped))
(DATA/'lexue-import'/'prerequisite-revision.json').write_text(dump({'version':version,'edges':edges,'skipped':skipped}),encoding='utf-8')
