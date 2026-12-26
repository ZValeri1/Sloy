@echo off
rem Sloy: photo-to-3D worker. Generator is set in settings.json -> figurine.generator
rem For hunyuan_mini point WORKER_PY to the python of the Hunyuan3D-2 environment, e.g.:
rem set WORKER_PY=C:\Users\you\Hunyuan3D-2\.venv\Scripts\python.exe
cd /d "%~dp0"
if "%WORKER_PY%"=="" set WORKER_PY=.venv\Scripts\python.exe
if not exist "%WORKER_PY%" (
  echo Run run_server.bat once first: it creates .venv.
  pause
  exit /b 1
)
"%WORKER_PY%" -m worker.worker %*
pause
