@echo off
:: Starts ONLY the Job Finder scheduler (hourly collection), using the venv python directly.
cd /d D:\nepal-it-job-finder\backend
D:\nepal-it-job-finder\.venv\Scripts\python.exe manage.py run_scheduler
