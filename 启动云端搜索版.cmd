@echo off
set ZHIXING_SEARCH_PROVIDER=dashscope
set ZHIXING_SEARCH_MODEL=qwen-plus
set ZHIXING_OPEN_RUBRIC_BINDINGS=1
set ZHIXING_OPEN_RUBRIC_PUBLICATION=1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start-cloud.ps1"
pause
