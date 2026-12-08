@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
    echo Run setup.bat in this folder first.
    exit /b 1
)
.venv\Scripts\python.exe manage.py runserver
