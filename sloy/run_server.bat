@echo off
rem Sloy: web server. First run creates .venv and installs packages.
cd /d "%~dp0"
set PY=
where py >nul 2>nul && set PY=py -3
if "%PY%"=="" where python >nul 2>nul && set PY=python
if "%PY%"=="" (
  echo Python not found. Install Python 3.10+ from python.org and tick "Add to PATH".
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  echo Creating .venv and installing packages, this takes 1-3 minutes...
  %PY% -m venv .venv || goto :fail
  ".venv\Scripts\python.exe" -m pip install --upgrade pip
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :fail
)
echo.
echo Site:  http://127.0.0.1:8000
echo Admin: http://127.0.0.1:8000/admin   (login and password: settings.json, section "admin")
echo Stop:  Ctrl+C
echo.
start "" "http://127.0.0.1:8000"
".venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
pause
exit /b 0
:fail
echo Setup failed, see the messages above.
pause
exit /b 1
