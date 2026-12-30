@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "PY=D:\mydjango\.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" manage.py runserver 127.0.0.1:8000
pause
