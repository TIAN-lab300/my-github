"""Allow teacher-reviewed subjective questions in the curriculum bank."""
from alembic import op

revision = '0040'
down_revision = '0039'


def upgrade():
    with op.get_context().autocommit_block():
        connection = op.get_bind()
        connection.exec_driver_sql('PRAGMA foreign_keys=OFF')
        try:
            connection.exec_driver_sql('BEGIN IMMEDIATE')
            schema = connection.exec_driver_sql(
                "SELECT sql FROM sqlite_master WHERE type='table' AND name='learning_question_versions'"
            ).scalar_one()
            if "CHECK(kind IN ('choice','fill'))" not in schema:
                raise RuntimeError('Unexpected learning question kind constraint')
            ancillary = connection.exec_driver_sql(
                "SELECT sql FROM sqlite_master WHERE tbl_name='learning_question_versions' "
                "AND type IN ('index','trigger') AND sql IS NOT NULL"
            ).scalars().all()
            table_declaration = (
                'CREATE TABLE "learning_question_versions"'
                if 'CREATE TABLE "learning_question_versions"' in schema
                else 'CREATE TABLE learning_question_versions'
            )
            replacement = schema.replace(
                table_declaration,
                'CREATE TABLE learning_question_versions_new', 1
            ).replace(
                "CHECK(kind IN ('choice','fill'))",
                "CHECK(kind IN ('choice','fill','subjective'))", 1
            )
            connection.exec_driver_sql(replacement)
            columns = ','.join(
                '"' + row[1] + '"'
                for row in connection.exec_driver_sql('PRAGMA table_info(learning_question_versions)')
            )
            connection.exec_driver_sql(
                f'INSERT INTO learning_question_versions_new({columns}) '
                f'SELECT {columns} FROM learning_question_versions'
            )
            connection.exec_driver_sql('DROP TABLE learning_question_versions')
            connection.exec_driver_sql(
                'ALTER TABLE learning_question_versions_new RENAME TO learning_question_versions'
            )
            for statement in ancillary:
                connection.exec_driver_sql(statement)
            connection.exec_driver_sql('''CREATE TABLE question_derivations(
                question_version_id TEXT PRIMARY KEY REFERENCES learning_question_versions(id),
                source_question_version_id TEXT NOT NULL REFERENCES learning_question_versions(id),
                transformation TEXT NOT NULL CHECK(transformation IN
                    ('choice_from_fill','fill_from_choice','subjective_from_reviewed_question')),
                created_at TEXT NOT NULL)''')
            connection.exec_driver_sql(
                'CREATE INDEX question_derivations_source ON question_derivations(source_question_version_id)'
            )
            if connection.exec_driver_sql('PRAGMA foreign_key_check').first():
                raise RuntimeError('Subjective question migration found an invalid foreign key')
            connection.exec_driver_sql('COMMIT')
        except Exception:
            connection.exec_driver_sql('ROLLBACK')
            raise
        finally:
            connection.exec_driver_sql('PRAGMA foreign_keys=ON')


def downgrade():
    raise RuntimeError('Restore a verified backup; subjective questions must be preserved.')
