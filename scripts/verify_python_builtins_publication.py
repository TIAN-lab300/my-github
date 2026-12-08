"""Inspect published Python builtins questions and their review evidence."""
import sqlite3
from pathlib import Path

db = sqlite3.connect(Path(__file__).resolve().parents[1] / 'backend/data/zhixing.db')
db.row_factory = sqlite3.Row
questions = db.execute("""SELECT id, phase, status, reviewer_id FROM learning_question_versions
    WHERE id LIKE 'python-builtins-20261201-%' ORDER BY phase,id""").fetchall()
counts = {'diagnostic': 0, 'practice': 0, 'retest': 0}
for question in questions:
    print(dict(question))
    citations = db.execute('SELECT count(*) FROM question_source_citations WHERE question_version_id=?', (question['id'],)).fetchone()[0]
    reviews = db.execute("""SELECT count(*) FROM curriculum_validation_events e
        JOIN curriculum_object_revisions r ON r.id=e.revision_id
        WHERE r.object_type='question_content' AND r.object_id=?
        AND e.method='human_review' AND e.status='passed' AND e.reviewer_id=?""",
        (question['id'], question['reviewer_id'])).fetchone()[0]
    print('citations', citations, 'human_reviews', reviews)
    assert question['status'] == 'published' and question['reviewer_id'] and citations == 1 and reviews == 1
    counts[question['phase']] += 1
assert counts == {'diagnostic': 3, 'practice': 3, 'retest': 3}, counts
print('published_counts', counts)
integrity = db.execute('PRAGMA quick_check').fetchone()[0]
foreign_key_violations = len(db.execute('PRAGMA foreign_key_check').fetchall())
print('quick_check', integrity)
print('foreign_key_violations', foreign_key_violations)
assert integrity == 'ok' and foreign_key_violations == 0
