@echo off
:: Starts ONLY the Job Finder scheduler (hourly collection), using the venv python directly.
cd /d "%~dp0"
"%~dp0.venv\Scripts\python.exe" manage.py run_scheduler
