"""Compile the desktop trial installer using an explicitly selected ISCC."""
import argparse
import subprocess
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument('--compiler', required=True)
parser.add_argument('--payload', required=True)
parser.add_argument('--browser', action='store_true')
args = parser.parse_args()
payload = Path(args.payload).resolve()
for item in ('runtime/pythonw.exe', 'scripts/browser_app.py' if args.browser else 'scripts/desktop.py',
             'scripts/browser-launch.pyw' if args.browser else 'scripts/desktop-launch.pyw',
             'frontend/dist/index.html', 'docs/curriculum/python-foundations/pack.json'):
    if not (payload / item).is_file():
        parser.error('Missing payload file: ' + item)
compiler = Path(args.compiler).resolve()
if not compiler.is_file():
    parser.error('Inno Setup compiler not found')
subprocess.run([str(compiler), '/DPayloadDir=' + str(payload),
                *(['/DLauncher=browser-launch.pyw', '/DInstallerName=Zhixing-Browser-Setup-Trial'] if args.browser else []),
                str(Path(__file__).with_name('desktop-installer.iss'))], check=True)
