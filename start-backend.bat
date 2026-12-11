@echo off
:: Starts ONLY the Job Finder server (Django) on port 8000, using the venv python directly.
cd /d "%~dp0"
"%~dp0.venv\Scripts\python.exe" manage.py runserver 127.0.0.1:8000
