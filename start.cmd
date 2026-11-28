@echo off
rem Learn Anything on Windows: runs start.ps1 (same steps as ./start). Double click it or run it in a terminal.
rem Options: --demo  --pull  --no-browser  --no-setup  --test  --get-voice [phonon|pocket|kokoro]
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start.ps1" %*
exit /b %ERRORLEVEL%
