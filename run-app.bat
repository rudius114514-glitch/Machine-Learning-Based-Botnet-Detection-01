@echo off
REM Botnet Detector One-Click Start Script

echo.
echo ===============================================
echo   Botnet Detector: One-Click Startup
echo ===============================================
echo.

cd /d "%~dp0"

if not exist "%~dp0run-backend.ps1" (
  echo Backend startup script not found.
  pause
  exit /b 1
)

if not exist "%~dp0run-frontend.ps1" (
  echo Frontend startup script not found.
  pause
  exit /b 1
)

echo Starting backend service in a new PowerShell window...
start "Botnet Backend" powershell -NoExit -ExecutionPolicy Bypass -File "%~dp0run-backend.ps1"

timeout /t 2 /nobreak >nul

echo Starting frontend service in a new PowerShell window...
start "Botnet Frontend" powershell -NoExit -ExecutionPolicy Bypass -File "%~dp0run-frontend.ps1"

echo.
echo Startup commands have been sent.
echo Backend:  http://127.0.0.1:9000/
echo Frontend: http://127.0.0.1:5173/
echo.
echo If this is the first run, dependency installation may take a little longer.
pause
