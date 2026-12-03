param([switch]$SkipUI)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$py = Join-Path $root ".venv\Scripts\python.exe"

if (-not (Test-Path $py)) {
    Write-Host "No .venv found. Run: python -m venv .venv ; .\.venv\Scripts\pip install -r requirements.txt" -ForegroundColor Red
    exit 1
}

Write-Host "[0/3] Secret scan ..." -ForegroundColor Cyan
& $py scripts\check_secrets.py
if ($LASTEXITCODE -ne 0) { Write-Host "FAILED at secret scan" -ForegroundColor Red; exit 1 }

Write-Host "[1/3] Validate question banks ..." -ForegroundColor Cyan
& $py scripts\validate_exercises.py
if ($LASTEXITCODE -ne 0) { Write-Host "FAILED at validate" -ForegroundColor Red; exit 1 }
