"""Exercise the published Python course as a test student on a DB copy."""
import os
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

root = Path(__file__).resolve().parents[1]
course = 'project-python-foundations'
skill = 'project-python-foundations-builtins'
with tempfile.TemporaryDirectory(prefix='zhixing-python-student-', ignore_cleanup_errors=True) as temp:
    with closing(sqlite3.connect(root / 'backend/data/zhixing.db')) as src, closing(sqlite3.connect(Path(temp) / 'zhixing.db')) as dst:
        src.backup(dst)
    os.environ['ZHIXING_DATA'] = temp
    from app.core.db import engine, insert, now, one, transaction
    from app.core.security import password
    from app.main import app
    from fastapi.testclient import TestClient

    with transaction() as db:
        insert(db, 'users', id='python-course-acceptance-student', username='python-course-acceptance-student',
            name='Python 课程验收学生', role='student', password_hash=password('Acceptance123!'),
            must_change=0, created_at=now())
        insert(db, 'budgets', user_id='python-course-acceptance-student')
    client = TestClient(app)
    def api(method, path, payload=None, expected=200):
        response = client.request(method, '/api/v1' + path, json=payload)
        print(method, path, response.status_code)
        if response.status_code != expected:
            print(response.text[:1000])
            raise AssertionError(f'{path}: expected {expected}, got {response.status_code}')
        return response.json()

    api('POST', '/auth/login', {'username':'python-course-acceptance-student', 'password':'Acceptance123!'}, 200)
    readiness = api('GET', f'/learning/courses/{course}/assessment-readiness?phase=diagnostic')
    assert readiness['skills'][0]['available_count'] == 3, readiness
    created = api('POST', '/learning/assessments', {'course_id':course, 'skill_ids':[skill],
        'phase':'diagnostic', 'per_skill':2}, 201)
    paper = api('GET', '/learning/assessments/' + created['id'])
    assert len(paper['questions']) == 2 and paper['status'] == 'open'
    with transaction() as db:
        answers = {row['id']:one(db,'SELECT answer FROM learning_question_versions WHERE id=:v',v=row['question_version_id'])['answer']
            for row in db.execute(__import__('sqlalchemy').text('SELECT id,question_version_id FROM learning_assessment_items WHERE assessment_id=:a'), {'a':created['id']}).mappings()}
    api('PUT', f"/learning/assessments/{created['id']}/draft", {'answers':answers})
    api('POST', f"/learning/assessments/{created['id']}/submit", {'answers':answers})
    submitted = api('GET', f"/learning/assessments/{created['id']}")
    assert submitted['status'] == 'submitted' and submitted['evaluation']['score'] == 100
    progress = api('GET', f'/learning/courses/{course}/progress')
    assert progress['skills'][0]['evaluation']['evidence_count'] == 2
    goal_response = client.post('/api/v1/learning/courses/' + course + '/goals', json={
        'assessment_id':created['id'], 'title':'Python 内置函数巩固', 'due_date':'2027-03-01', 'weekly_minutes':180})
    print('POST course goal', goal_response.status_code, goal_response.text[:1200])
    assert goal_response.status_code == 201
    after_goal = api('GET', f'/learning/courses/{course}/assessment-readiness?phase=diagnostic')
    assert after_goal['skills'][0]['available_count'] == 1, after_goal
    from app.services.assessment_sessions import expose
    from app.api.learning_catalog import available_questions
    with transaction() as db:
        student = one(db, 'SELECT * FROM users WHERE id=:i', i='python-course-acceptance-student')
        practice_questions = available_questions(db, student, course, skill, 'practice')
        assert len(practice_questions) == 3
        expose(db, student['id'], [practice_questions[0]], source='cross_entry_acceptance')
    after_cross_entry = api('GET', f'/learning/courses/{course}/assessment-readiness?phase=practice')
    assert after_cross_entry['skills'][0]['available_count'] == 2, after_cross_entry
    print('student_flow', {'paper_id':created['id'], 'score':submitted['evaluation']['score'],
        'evidence_count':progress['skills'][0]['evaluation']['evidence_count'],
        'goal_status':goal_response.status_code, 'diagnostic_after_goal':1,
        'practice_after_cross_entry_exposure':2, 'isolated_database':True})
    client.close()
    engine.dispose()
