@echo off
:: Nepal IT Job Finder — starts the backend, frontend, and scheduler.
:: Run this file from the repo root, after the one-time setup in README.md
:: (venv, pip install, npm install, migrate). Closing a window stops that
:: process; Ctrl+C inside a window stops it too.

cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] .venv not found. Run the setup steps in README.md first:
    echo         python -m venv .venv
    echo         .venv\Scripts\activate
    echo         pip install -r requirements.txt
    pause
    exit /b 1
)
if not exist "frontend\node_modules" (
    echo [ERROR] frontend\node_modules not found. Run this first:
    echo         cd frontend
    echo         npm install
    pause
    exit /b 1
)
if not exist "backend\db.sqlite3" (
    echo [NOTE] backend\db.sqlite3 not found. The backend will create it,
    echo        but run the migrations first on a fresh clone:
    echo        cd backend
    echo        ..\.venv\Scripts\python.exe manage.py migrate
    echo.
)

start "Job Finder - backend" /d "%~dp0backend" cmd /k ""%~dp0.venv\Scripts\python.exe" manage.py runserver"
start "Job Finder - frontend" /d "%~dp0frontend" cmd /k "npm run dev"
start "Job Finder - scheduler" /d "%~dp0backend" cmd /k ""%~dp0.venv\Scripts\python.exe" manage.py run_scheduler"

echo.
echo All three windows started:
echo   Backend   http://127.0.0.1:8000
echo   Frontend  http://localhost:5173
echo   Scheduler runs in its own window (hourly collection)
