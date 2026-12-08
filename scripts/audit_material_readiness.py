"""Read-only inventory; published status is not a teacher approval."""
import argparse
import json
import sqlite3
from pathlib import Path


def audit(path):
    path = Path(path).resolve()
    with sqlite3.connect(path.as_uri() + '?mode=ro', uri=True) as db:
        db.execute('PRAGMA query_only=ON')
        return {
            'scope': 'inventory_only_not_release_approval',
            'database_integrity': db.execute('PRAGMA quick_check').fetchone()[0],
            'foreign_key_errors': len(db.execute('PRAGMA foreign_key_check').fetchall()),
            'published_learning_questions': db.execute(
                "SELECT count(*) FROM learning_question_versions WHERE status='published'").fetchone()[0],
            'published_without_reviewer': db.execute(
                "SELECT count(*) FROM learning_question_versions WHERE status='published' AND reviewer_id IS NULL").fetchone()[0],
            'phase_counts': dict(db.execute(
                "SELECT phase,count(*) FROM learning_question_versions WHERE status='published' GROUP BY phase").fetchall()),
            'question_exposure_records': db.execute('SELECT count(*) FROM question_exposures').fetchone()[0],
            'bank_review_records': db.execute('SELECT count(*) FROM bank_reviews').fetchone()[0],
            'formal_integration_approved': False,
            'limitations': ['Non-null reviewer alone does not establish a complete immutable approval',
                            'Phase counts do not prove distinct content or unexposed retest coverage',
                            'Existing published material is not modified or reclassified']}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('database')
    args = parser.parse_args()
    print(json.dumps(audit(args.database), ensure_ascii=False, indent=2))
