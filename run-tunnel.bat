@echo off
:: Nepal IT Job Finder - public link (trycloudflare).
:: Double-click this file: it starts the tunnel, prints your public link
:: here, and opens it in your browser.
:: The link stays up while the "JobFinder Tunnel" window is open.
:: Closing that window kills the link - run this file again for a new one.
cd /d D:\nepal-it-job-finder

:: The site itself must be running (http://localhost:5173).
curl -s -o nul --max-time 5 http://127.0.0.1:5173/
if errorlevel 1 (
  echo [ERROR] The site is not running on http://localhost:5173
  echo Run start.bat first, wait for the frontend window, then run this again.
  pause
  exit /b 1
)

:: Stop any old tunnel - one tunnel at a time.
taskkill /F /IM cloudflared.exe >nul 2>&1
del /Q tunnel.log >nul 2>&1

:: Start the tunnel in its own window.
start "JobFinder Tunnel" cmd /c ""C:\Program Files (x86)\cloudflared\cloudflared.exe" tunnel --url http://127.0.0.1:5173 --no-autoupdate > D:\nepal-it-job-finder\tunnel.log 2>&1"

echo Waiting for the tunnel link...
set TRIES=0
:wait
ping -n 3 127.0.0.1 >nul
set /a TRIES+=1
findstr /R /C:"https://.*trycloudflare.com" D:\nepal-it-job-finder\tunnel.log >nul 2>&1
if not errorlevel 1 goto found
if %TRIES% GEQ 15 (
  echo [ERROR] No link after about 30 seconds. Check the "JobFinder Tunnel" window for errors.
  pause
  exit /b 1
)
goto wait

:found
echo.
echo Your public link:
findstr /R /C:"https://.*trycloudflare.com" D:\nepal-it-job-finder\tunnel.log
for /f "tokens=4" %%U in ('findstr /R /C:"https://.*trycloudflare.com" D:\nepal-it-job-finder\tunnel.log') do set "URL=%%U"
if "%URL:~0,5%"=="https" (
  echo.
  echo Opening it in your browser now.
  start "" "%URL%"
)
echo.
echo Keep the "JobFinder Tunnel" window open - closing it kills the link.
echo Run this file again any time for a fresh link.
pause
