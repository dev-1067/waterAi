@echo off
rem Starts JalRakshak AI and opens it in the browser. Close this window to stop it.
cd /d "%~dp0backend"
if not exist "..\.venv\Scripts\python.exe" (
  echo First-time setup is needed. See "Run it" in README.md.
  pause
  exit /b 1
)
start "" /min cmd /c "ping -n 6 127.0.0.1 >nul & start http://127.0.0.1:8400"
echo JalRakshak AI is starting on http://127.0.0.1:8400
"..\.venv\Scripts\python.exe" run.py
pause
