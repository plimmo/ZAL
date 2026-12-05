@echo off
cd /d "%~dp0"
echo Запуск бэкенда ZAL...
set "PYTHON=%~dp0.venv\Scripts\python.exe"
if not exist "%PYTHON%" set "PYTHON=python"
"%PYTHON%" -m uvicorn main:app --reload
pause
