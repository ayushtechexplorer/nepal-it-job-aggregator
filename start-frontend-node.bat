@echo off
:: Starts ONLY the Job Finder frontend (Vite) on port 5173, using node directly.
cd /d D:\nepal-it-job-finder\frontend
"C:\Program Files\nodejs\node.exe" node_modules\vite\bin\vite.js --port 5173 --host 127.0.0.1
