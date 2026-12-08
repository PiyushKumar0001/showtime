@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto install

for %%V in (3.12 3.13 3.14) do (
    py -%%V -c "import venv" >nul 2>&1
    if not errorlevel 1 (
        echo Using Python %%V.
        py -%%V -m venv .venv
        if errorlevel 1 exit /b 1
        goto install
    )
)
python -c "import sys, venv; sys.exit(sys.version_info[:2] not in [(3,12), (3,13), (3,14)])" >nul 2>&1
if errorlevel 1 (
    echo Showtime needs Python 3.12, 3.13, or 3.14. Run py -0p to list your Windows installations.
    echo To install Python 3.13, run: winget install --id Python.Python.3.13 --exact
    exit /b 1
)
python -m venv .venv
if errorlevel 1 exit /b 1

:install
.venv\Scripts\python.exe -c "import sys; sys.exit(sys.version_info[:2] not in [(3,12), (3,13), (3,14)])"
if errorlevel 1 (
    echo Check the Python version in .venv. Rename the old environment and run setup.bat again.
    exit /b 1
)
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 exit /b 1
if not exist .env copy .env.example .env >nul
.venv\Scripts\python.exe manage.py migrate
if errorlevel 1 exit /b 1
.venv\Scripts\python.exe manage.py seed_showtime
if errorlevel 1 exit /b 1
echo Showtime is ready. Run run_server.bat to open the local server.
