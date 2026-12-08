"""Link the reviewed Python built-ins source without importing unreviewed question packs."""
import json
from app.core.db import transaction,one,run,insert,now,uid,audit

COURSE='project-python-foundations'
CHAPTER='project-python-foundations-chapter-builtins'
SKILL='project-python-foundations-builtins'
RESOURCE='81627853d5384f778bc8490671fdcbc9'
VERSION='56cb6ea7617741fcb8f11d1934babfad'
HASH='19138905fa7580edee7c16475f89b6e12d94ae8b44ddf25c436a37811cb7c02a'

def apply():
    with transaction() as db:
        source=one(db,'''SELECT r.scope,r.status,r.source_license,r.current_version,
            v.hash,v.review_status,v.parse_status,v.index_status,v.extraction_json
            FROM resources r JOIN resource_versions v ON v.id=r.current_version
            WHERE r.id=:r''',r=RESOURCE)
        if not source or source['scope']!='school' or source['status']!='published' or source['current_version']!=VERSION or source['hash']!=HASH or source['review_status']!='approved' or source['parse_status']!='ready' or source['index_status']!='indexed':
            raise ValueError('Reviewed source version changed; inspect before linking')
        if 'PSF License Version 2' not in source['source_license'] or json.loads(source['extraction_json']).get('domain')!='docs.python.org':
            raise ValueError('Source provenance or license is incomplete')
        course=one(db,'SELECT * FROM curriculum_catalog_courses WHERE id=:c',c=COURSE)
        if course and course['name']!='Python 函数与递归基础（项目补充课）':
            raise ValueError('Course identity collision')
        if not course:
            insert(db,'curriculum_catalog_courses',id=COURSE,name='Python 函数与递归基础（项目补充课）',year=None,
                category='项目补充课程',elective=1,assessment_mode='single_choice',status='published',
                source_basis='项目补充课程；非官方培养方案。当前只关联经审核的 Python 官方文档，未导入项目题包。')
        skill=one(db,'SELECT * FROM curriculum_catalog_skills WHERE id=:s',s=SKILL)
        if skill and (skill['course_id']!=COURSE or skill['name']!='Python 内置函数与类型'):
            raise ValueError('Skill identity collision')
        if not skill:
            insert(db,'curriculum_catalog_skills',id=SKILL,course_id=COURSE,name='Python 内置函数与类型',status='project_technical_checked')
        if not one(db,'SELECT id FROM learning_chapters WHERE id=:h',h=CHAPTER):
            insert(db,'learning_chapters',id=CHAPTER,course_id=COURSE,title='Python 内置函数与类型',position=1)
        run(db,'INSERT OR IGNORE INTO learning_skill_chapters(course_id,chapter_id,skill_id) VALUES(:c,:h,:s)',c=COURSE,h=CHAPTER,s=SKILL)
        linked=one(db,'SELECT id FROM learning_material_links WHERE course_id=:c AND skill_id=:s AND resource_version_id=:v',c=COURSE,s=SKILL,v=VERSION)
        if not linked:
            linked_id=uid()
            insert(db,'learning_material_links',id=linked_id,course_id=COURSE,skill_id=SKILL,resource_id=RESOURCE,
                resource_version_id=VERSION,locator='Python 3.14 官方文档《内置函数》；PSF License Version 2')
            audit(db,None,'python_builtins_source_linked',linked_id)
        else:linked_id=linked['id']
        from app.services.curriculum_search import rebuild
        rebuild(db)
    return {'course_id':COURSE,'skill_id':SKILL,'material_link_id':linked_id}

if __name__=='__main__':
    print(json.dumps(apply(),ensure_ascii=False))
