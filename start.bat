@echo off
:: Nepal IT Job Finder - starts the server and the scheduler.
:: Django serves the page (templates/index.html) and the API on one port.
:: Run this file from the project folder, after the one-time setup in
:: README.md (venv, pip install, migrate).
:: Closing a window stops that process; Ctrl+C inside a window stops it too.

cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] .venv not found. Run the setup steps in README.md first:
    echo         python -m venv .venv
    echo         .venv\Scripts\activate
    echo         pip install -r requirements.txt
    pause
    exit /b 1
)
if not exist "db.sqlite3" (
    echo [NOTE] db.sqlite3 not found. The server will create it,
    echo        but run the migrations first on a fresh clone:
    echo        .venv\Scripts\python.exe manage.py migrate
    echo.
)

start "Job Finder - server" /d "%~dp0" cmd /k ""%~dp0.venv\Scripts\python.exe" manage.py runserver"
start "Job Finder - scheduler" /d "%~dp0" cmd /k ""%~dp0.venv\Scripts\python.exe" manage.py run_scheduler"

echo.
echo Both windows started:
echo   Site + API  http://127.0.0.1:8000
echo   Scheduler runs in its own window (hourly collection)
