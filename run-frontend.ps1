# Botnet Detector Vue Frontend Start Script

Write-Host "===============================================" -ForegroundColor Cyan
Write-Host "  Botnet Detector: Starting Vue Frontend" -ForegroundColor Cyan
Write-Host "===============================================" -ForegroundColor Cyan
Write-Host ""

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$frontendRoot = Join-Path $projectRoot "frontend"
Set-Location $frontendRoot

$npmCmd = Get-Command npm -ErrorAction SilentlyContinue
if (-not $npmCmd) {
    Write-Host "npm not found." -ForegroundColor Red
    exit 1
}

if (-not (Test-Path "node_modules")) {
    Write-Host "Installing frontend dependencies..." -ForegroundColor Yellow
    npm install
}

Write-Host ""
Write-Host "Frontend URL: http://127.0.0.1:5173/" -ForegroundColor Cyan
Write-Host "Proxy API:    http://127.0.0.1:9000/api" -ForegroundColor DarkCyan
Write-Host ""

npm run dev
