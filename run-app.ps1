# Botnet Detector One-Click Start Script

Write-Host "===============================================" -ForegroundColor Cyan
Write-Host "  Botnet Detector: One-Click Startup" -ForegroundColor Cyan
Write-Host "===============================================" -ForegroundColor Cyan
Write-Host ""

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$backendScript = Join-Path $projectRoot "run-backend.ps1"
$frontendScript = Join-Path $projectRoot "run-frontend.ps1"

if (-not (Test-Path $backendScript)) {
    Write-Host "Backend startup script not found: $backendScript" -ForegroundColor Red
    exit 1
}

if (-not (Test-Path $frontendScript)) {
    Write-Host "Frontend startup script not found: $frontendScript" -ForegroundColor Red
    exit 1
}

Write-Host "Starting backend service in a new PowerShell window..." -ForegroundColor Green
Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-ExecutionPolicy", "Bypass",
    "-File", $backendScript
)

Start-Sleep -Seconds 2

Write-Host "Starting frontend service in a new PowerShell window..." -ForegroundColor Green
Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-ExecutionPolicy", "Bypass",
    "-File", $frontendScript
)

Write-Host ""
Write-Host "Startup commands have been sent." -ForegroundColor Cyan
Write-Host "Backend:  http://127.0.0.1:9000/" -ForegroundColor Yellow
Write-Host "Frontend: http://127.0.0.1:5173/" -ForegroundColor Yellow
Write-Host ""
Write-Host "If this is the first run, dependency installation may take a little longer." -ForegroundColor DarkYellow
