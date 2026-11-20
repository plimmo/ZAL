@echo off
echo Запуск бэкенда ZAL...
C:\Users\User\AppData\Local\Programs\Python\Python311\python.exe -m uvicorn main:app --reload
pause
