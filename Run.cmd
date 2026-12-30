@echo off
setlocal
if not defined SLOY_DOCKER_PORT set "SLOY_DOCKER_PORT=8082"

powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0set-docker-meshy-key.ps1" -Start
if errorlevel 1 goto failed

set "SLOY_PAGE=http://127.0.0.1:%SLOY_DOCKER_PORT%/photo/meshy"
curl.exe --fail --silent --retry 20 --retry-delay 1 --retry-all-errors --max-time 3 --retry-max-time 30 --output NUL "%SLOY_PAGE%"
if errorlevel 1 goto failed

start "" "%SLOY_PAGE%"
exit /b 0

:failed
echo.
echo Could not launch Sloy. Check Docker Desktop and the message above.
pause
exit /b 1
