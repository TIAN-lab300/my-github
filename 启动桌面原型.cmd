@echo off
cd /d "%~dp0"
if not exist "%~dp0.venv\Scripts\pythonw.exe" goto failed
start "" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0scripts\desktop-launch.pyw"
exit /b 0
:failed
echo Missing Python environment. See docs/deployment for setup instructions.
pause
exit /b 1
