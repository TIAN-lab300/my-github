"""Windowed development entry point; distributed runtime packaging is pending."""
import runpy
from pathlib import Path
import ctypes
import traceback

try:
    runpy.run_path(str(Path(__file__).resolve().with_name('desktop.py')), run_name='__main__')
except Exception:
    ctypes.windll.user32.MessageBoxW(
        0, '桌面版启动失败。请检查桌面依赖安装情况。\n\n' + traceback.format_exc()[-1800:],
        '知行启动错误', 0x10)
