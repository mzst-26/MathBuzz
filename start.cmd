@echo off
rem MathBuzz on Windows: runs start.ps1 (same steps as ./start). Double click it or run it in a terminal.
rem Options: --demo  --no-browser  --no-setup  --test  --port N
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start.ps1" %*
set RC=%ERRORLEVEL%
rem keep the window open on failure so a double-click user can read the error
if not "%RC%"=="0" pause
exit /b %RC%
