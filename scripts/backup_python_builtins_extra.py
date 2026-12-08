"""Create a consistent SQLite backup before expanding the builtins question bank."""
import sqlite3
from pathlib import Path

root = Path(__file__).resolve().parents[1]
source = root / 'backend/data/zhixing.db'
destination = root / 'runtime-data/backup-pre-python-builtin-extra-20261201/zhixing.db'
destination.parent.mkdir(parents=True, exist_ok=True)
if destination.exists():
    raise SystemExit(f'Backup already exists: {destination}')
with sqlite3.connect(source) as src, sqlite3.connect(destination) as dst:
    src.backup(dst)
    print('backup', destination)
    print('quick_check', dst.execute('PRAGMA quick_check').fetchone()[0])
    print('foreign_key_violations', len(dst.execute('PRAGMA foreign_key_check').fetchall()))
