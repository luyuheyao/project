@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "PY=D:\mydjango\.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" manage.py test bookmate -v 1
"%PY%" -X utf8 tests\test_tokenizer.py
"%PY%" -X utf8 tests\test_recommender.py
pause
