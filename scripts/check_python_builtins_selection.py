"""Check course-paper selection and retest exposure filtering on a DB copy."""
import os
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

root = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory(prefix='zhixing-builtins-selection-') as temp:
    target = Path(temp) / 'zhixing.db'
    with closing(sqlite3.connect(root / 'backend/data/zhixing.db')) as source, closing(sqlite3.connect(target)) as backup:
        source.backup(backup)
    os.environ['ZHIXING_DATA'] = temp
    from app.core.db import engine, one, run, transaction
    from app.api.learning_catalog import available_questions, create_paper, Paper

    with transaction() as db:
        run(db, "UPDATE learning_question_versions SET status='published' WHERE id LIKE 'python-builtins-20261201-%-v1'")
        student = one(db, "SELECT * FROM users WHERE role='student' AND status='active' ORDER BY id LIMIT 1")
        if not student:
            raise RuntimeError('No active student in database copy')
        counts = {phase: len(available_questions(db, student, 'project-python-foundations',
            'project-python-foundations-builtins', phase)) for phase in ('diagnostic', 'practice', 'retest')}
        assert counts == {'diagnostic': 3, 'practice': 3, 'retest': 3}, counts
    paper = create_paper(Paper(course_id='project-python-foundations',
        skill_ids=['project-python-foundations-builtins'], phase='retest', per_skill=1), user=student)
    with transaction() as db:
        after = len(available_questions(db, student, 'project-python-foundations',
            'project-python-foundations-builtins', 'retest'))
        assert after == 2, after
        assert one(db, 'SELECT count(*) AS n FROM learning_assessment_items WHERE assessment_id=:a', a=paper['id'])['n'] == 1
    print({'available_before': counts, 'retest_available_after_first_paper': after,
           'first_paper_questions': 1, 'isolated_database': True})
    engine.dispose()
