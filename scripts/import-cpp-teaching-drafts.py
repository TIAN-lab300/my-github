"""Import review-only resources/questions. No publish or material-link calls."""
import json,os,sqlite3
from pathlib import Path
import httpx
root=Path(__file__).resolve().parents[1]
package=json.loads((root/os.environ.get('ZHIXING_TEACHING_PACKAGE','output/cpp-complete-teaching-drafts-20261208.json')).read_text(encoding='utf-8'))
output=root/os.environ.get('ZHIXING_TEACHING_MANIFEST','output/cpp-teaching-draft-import-20261208.json')
course_id=package.get('course_id','public-C06');label=package.get('course_label','C++');marker=package.get('source_marker','cpp-draft-20261208')
report=json.loads(output.read_text(encoding='utf-8')) if output.exists() else {'course_id':course_id,'resources':{},'questions':{},'published':False}
assert report['course_id']==course_id
def save():output.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
def read(sql,args=()):
    db=sqlite3.connect((root/'backend/data/zhixing.db').as_uri()+'?mode=ro',uri=True);db.row_factory=sqlite3.Row
    result=[dict(row) for row in db.execute(sql,args)];db.close();return result
assert package['units_count']==len(package['units']) and package['questions_count']==sum(len(u['questions']) for u in package['units']) and not package['publish_allowed']
with httpx.Client(base_url='http://127.0.0.1:8000/api/v1',trust_env=False,timeout=30) as client:
    response=client.post('/auth/login',json={'username':'admin','password':os.environ['ZHIXING_ACCEPTANCE_PASSWORD']});response.raise_for_status()
    try:
        for unit in package['units']:
            sid=unit['skill_id']
            if sid not in report['resources']:
                title='【待审核】'+label+'导学：'+unit['title']
                body=unit['body']+'\n\n技术核对参考：'+unit['source_url']+'\n\n状态：AI原创导学草稿，未完成专业复核，禁止据此宣称正式课程已齐备。'
                response=client.post('/resources',data={'title':title,'description':label+'课程 '+course_id+'；知识点 '+sid+'；原创导学草稿，待人工复核，未做编译运行验收。','tags':label+',导学草稿,20261208,待审核','source_license':'项目原创AI辅助导学草稿；外部链接仅作技术参考，不复制来源正文；需审核后发布。','cloud_allowed':'false'},files={'files':(sid+'.txt',body.encode('utf-8'),'text/plain')});response.raise_for_status()
                created=response.json()[0];assert 'error' not in created or not created['error']
                report['resources'][sid]={'resource_id':created['id'],'version_id':created['version_id'],'status':'draft','title':title};save()
            for question in unit['questions']:
                key=sid+':'+question['phase']
                if key in report['questions']:continue
                source=marker+'；AI原创待审核；参考 '+unit['source_url']
                existing=read("SELECT id,status FROM learning_question_versions WHERE course_id=? AND skill_id=? AND phase=? AND prompt=? AND source=?",(course_id,sid,question['phase'],question['prompt'],source))
                if existing:
                    assert len(existing)==1 and existing[0]['status']=='draft'
                    created=existing[0]
                else:
                    response=client.post('/learning/questions',json={'course_id':course_id,'skill_id':sid,'phase':question['phase'],'kind':'choice','prompt':question['prompt'],'options':question['options'],'answer':question['answer'],'explanation':question['explanation'],'source':source});response.raise_for_status();created=response.json()
                assert created['status']=='draft'
                report['questions'][key]={'version_id':created['id'],'status':'draft'};save()
        for item in report['resources'].values():
            assert read('SELECT status FROM resources WHERE id=?',(item['resource_id'],))[0]['status']=='draft'
        for item in report['questions'].values():
            assert read('SELECT status FROM learning_question_versions WHERE id=?',(item['version_id'],))[0]['status']=='draft'
        report.update(resource_count=len(report['resources']),question_count=len(report['questions']),all_draft_status_verified=True,material_links_created=0,publish_calls=0);save()
    finally:client.post('/auth/logout')
print(json.dumps({'resource_drafts':len(report['resources']),'question_drafts':len(report['questions']),'published':False}))
