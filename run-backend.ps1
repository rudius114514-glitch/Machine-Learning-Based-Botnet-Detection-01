# Botnet Detector FastAPI Start Script

Write-Host "===============================================" -ForegroundColor Cyan
Write-Host "  Botnet Detector: Starting FastAPI Backend" -ForegroundColor Cyan
Write-Host "===============================================" -ForegroundColor Cyan
Write-Host ""

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $projectRoot

$pythonCandidates = @(
    "C:\Users\laoliu\.conda\envs\botnet_env\python.exe",
    (Join-Path $projectRoot ".venv\Scripts\python.exe"),
    (Join-Path $projectRoot "venv\Scripts\python.exe")
)

$pyExe = $null
foreach ($candidate in $pythonCandidates) {
    if (Test-Path $candidate) {
        $pyExe = $candidate
        break
    }
}

if (-not $pyExe) {
    $pyCmd = Get-Command python -ErrorAction SilentlyContinue
    if (-not $pyCmd) {
        Write-Host "Python not found." -ForegroundColor Red
        exit 1
    }
    $pyExe = "python"
}

Write-Host "Checking backend dependencies..." -ForegroundColor Green
& $pyExe -c "import fastapi, uvicorn, pandas, numpy, joblib, sklearn" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Installing dependencies from requirements.txt ..." -ForegroundColor Yellow
    & $pyExe -m pip install -r requirements.txt
}

Write-Host ""
Write-Host "Backend URL: http://127.0.0.1:9000/" -ForegroundColor Cyan
Write-Host ""

& $pyExe -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 9000
