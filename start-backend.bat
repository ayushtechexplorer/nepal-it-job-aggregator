@echo off
:: Starts ONLY the Job Finder backend (Django) on port 8000, using the venv python directly.
cd /d D:\nepal-it-job-finder\backend
D:\nepal-it-job-finder\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
