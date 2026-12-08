"""Read-only formal catalogue coverage report; never imports application startup."""
import json
import sqlite3
from pathlib import Path

root=Path(__file__).resolve().parents[1]
database=root/'backend/data/zhixing.db'
db=sqlite3.connect(database.as_uri()+'?mode=ro',uri=True)
db.row_factory=sqlite3.Row
db.execute('PRAGMA query_only=ON')
with db:
    courses=[dict(row) for row in db.execute('''SELECT c.id,c.name,
        (SELECT count(*) FROM curriculum_course_skills cs WHERE cs.course_id=c.id) skill_count,
        (SELECT count(*) FROM learning_chapters ch WHERE ch.course_id=c.id) chapter_count,
        (SELECT count(DISTINCT sc.skill_id) FROM learning_skill_chapters sc
          JOIN curriculum_course_skills cs ON cs.course_id=sc.course_id AND cs.skill_id=sc.skill_id
          WHERE sc.course_id=c.id) assigned_skill_count,
        (SELECT count(*) FROM learning_question_versions q WHERE q.course_id=c.id AND q.status='published') published_question_versions
        FROM curriculum_catalog_courses c ORDER BY c.name,c.id''')]
    versions=[dict(row) for row in db.execute('SELECT id,active FROM curriculum_relation_versions')]
    counts={table:db.execute('SELECT count(*) FROM '+table).fetchone()[0] for table in
            ['curriculum_skill_prerequisites','curriculum_chapter_prerequisites','curriculum_course_prerequisites']}
    integrity=db.execute('PRAGMA quick_check').fetchone()[0]
    phase_coverage=[dict(row) for row in db.execute('''SELECT c.name AS course_name,s.id AS skill_id,s.name AS skill_name,
        sum(CASE WHEN q.phase='diagnostic' THEN 1 ELSE 0 END) diagnostic,
        sum(CASE WHEN q.phase='practice' THEN 1 ELSE 0 END) practice,
        sum(CASE WHEN q.phase='retest' THEN 1 ELSE 0 END) retest
        FROM curriculum_course_skills cs JOIN curriculum_catalog_courses c ON c.id=cs.course_id
        JOIN curriculum_catalog_skills s ON s.id=cs.skill_id
        LEFT JOIN learning_question_versions q ON q.course_id=cs.course_id AND q.skill_id=cs.skill_id AND q.status='published'
        WHERE EXISTS(SELECT 1 FROM learning_chapters ch WHERE ch.course_id=c.id)
        GROUP BY c.id,s.id ORDER BY c.name,s.name''')]
db.close()
report={'database_access':'read-only','integrity':integrity,'courses':courses,'relation_versions':versions,
        'published_question_phase_counts':phase_coverage,
        'historical_relation_counts':counts,'warning':'Chapter/question counts do not establish teaching accuracy or diagnostic coverage.'}
destination=root/'output/formal-chapter-prerequisite-readonly-20261207.json'
destination.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'integrity':integrity,'courses':len(courses),'with_chapters':sum(c['chapter_count']>0 for c in courses),
                  'with_published_questions':sum(c['published_question_versions']>0 for c in courses),
                  'historical_relation_counts':counts,'report':str(destination)},ensure_ascii=False))
