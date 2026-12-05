@echo off
cd /d "%~dp0"
echo Запуск UI ZAL...
set "PYTHON=%~dp0.venv\Scripts\python.exe"
if not exist "%PYTHON%" set "PYTHON=python"
"%PYTHON%" app_ui.py
pause
