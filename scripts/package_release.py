"""Build a clean runtime archive from an explicit allowlist, never from live data."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
TREES = ('backend/app', 'backend/migrations', 'frontend/dist', 'docs/deployment')
FILES = ('release.json', 'README.md', 'RUNNING.md', '.env.example',
         'docs/curriculum/mooc-course-links.json',
         'backend/alembic.ini', 'backend/requirements-lock.txt',
         'backend/requirements.txt', 'backend/requirements-media.txt',
         'scripts/run.py', 'scripts/migration_backup.py', 'scripts/verify_package.py', 'scripts/start.ps1', 'scripts/start-cloud.ps1',
         'scripts/start-lan.ps1', 'scripts/init.ps1', 'scripts/install.ps1',
         '启动云端搜索版.cmd', '启动云端版.cmd',
         '安装与检查.cmd', '初始化管理员.cmd', '启动本地版.cmd')


def build(destination, content_only=False):
    destination = Path(destination).resolve()
    if destination.exists():
        raise ValueError('输出文件已存在，请使用新名称以保留旧版本')
    content_files = ('bit-cs-all-years-draft.json', 'public-sources-catalog.json',
                     'question-answer-sources.json', 'question-review-drafts.json')
    selected = ({ROOT / 'docs/curriculum' / name for name in content_files}
                if content_only else {ROOT / name for name in FILES})
    for name in (('docs/curriculum/python-foundations',) if content_only else TREES):
        selected.update(p for p in (ROOT / name).rglob('*')
                        if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc')
    if not (ROOT / 'frontend/dist/index.html').is_file():
        raise ValueError('缺少前端构建')
    entries = {}
    for path in sorted(selected):
        if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
            raise ValueError('打包文件必须位于项目目录内且不是符号链接')
        entries[path.relative_to(ROOT).as_posix()] = path.read_bytes()
    manifest = {'package_type': 'curriculum-import-trial' if content_only else 'windows-runtime-trial',
                'release': json.loads((ROOT / 'release.json').read_bytes()),
                'files': {name: hashlib.sha256(data).hexdigest() for name, data in entries.items()},
                'excludes': ['business database', 'credentials', 'API keys', 'test data', 'model weights'],
                'limitations': ['Requires Python and online dependency installation',
                                'No bundled course library or model weights',
                                'Independent Windows machine acceptance pending']}
    destination.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(destination, 'x', ZIP_DEFLATED) as archive:
        for name, data in entries.items():
            archive.writestr(name, data)
        archive.writestr('content-manifest.json' if content_only else 'package-manifest.json', json.dumps(manifest, ensure_ascii=False, indent=2))
    digest = hashlib.sha256(destination.read_bytes()).hexdigest()
    destination.with_suffix(destination.suffix + '.sha256').write_text(digest + '  ' + destination.name + '\n')
    print(json.dumps({'archive': str(destination), 'files': len(entries), 'sha256': digest}, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('destination')
    parser.add_argument('--content-only', action='store_true')
    args = parser.parse_args()
    build(args.destination, args.content_only)
