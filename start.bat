@echo off
cd /d "%~dp0"
echo Starting SQLBox ...
powershell -ExecutionPolicy Bypass -File "scripts\dev.ps1"
