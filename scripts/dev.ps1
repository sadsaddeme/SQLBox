param([switch]$NoBrowser)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$py = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    Write-Host "No .venv found. Run: python -m venv .venv ; .\.venv\Scripts\pip install -r requirements.txt" -ForegroundColor Red
    exit 1
}

foreach ($port in 8000, 8501) {
    if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) {
        Write-Host "Port $port is already in use. Run stop.bat first (or close the old windows)." -ForegroundColor Yellow
        exit 1
    }
}

Write-Host "[1/2] Starting API  http://127.0.0.1:8000/docs" -ForegroundColor Cyan
Start-Process -FilePath $py `
    -ArgumentList "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "8000" `
    -WorkingDirectory (Join-Path $root "services\sql-api") -WindowStyle Minimized

Start-Sleep -Seconds 2

Write-Host "[2/2] Starting Web  http://127.0.0.1:8501" -ForegroundColor Cyan
Start-Process -FilePath $py `
    -ArgumentList "-m", "streamlit", "run", "app.py", "--server.port", "8501", "--server.address", "127.0.0.1" `
    -WorkingDirectory (Join-Path $root "apps\web") -WindowStyle Minimized

if (-not $NoBrowser) {
    Start-Sleep -Seconds 3
    Start-Process "http://127.0.0.1:8501"
}

Write-Host "Started. Close the two minimized console windows to stop." -ForegroundColor Green
