@echo off
REM Phone Storage Organizer - PC agent (Windows)
REM Double-click: builds a phone storage report. Nothing is deleted from the phone.
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (
  py pc_agent.py %*
) else (
  python pc_agent.py %*
)
echo.
pause
