@echo off
:: Starts ONLY the Job Finder frontend (Vite) on port 5173.
:: Use this when the frontend window was closed but the backend is still running.
cd /d "%~dp0frontend"
npm run dev -- --port 5173 --host 127.0.0.1
pause
