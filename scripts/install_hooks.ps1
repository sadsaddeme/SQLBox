param()

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$hook = Join-Path $root ".git\hooks\pre-commit"

if (-not (Test-Path (Join-Path $root ".git"))) {
    Write-Host "Not a git repo. Run git init first." -ForegroundColor Red
    exit 1
}

$content = @"
#!/bin/sh
python scripts/check_secrets.py || exit 1
"@
Set-Content -Path $hook -Encoding ascii -Value $content
Write-Host "Installed pre-commit hook: $hook" -ForegroundColor Green
Write-Host "Now every commit runs scripts/check_secrets.py first." -ForegroundColor Green
