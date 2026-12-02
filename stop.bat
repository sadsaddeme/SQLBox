@echo off
echo Stopping SQLBox (ports 8000 / 8501) ...
for %%P in (8000 8501) do (
  for /f "tokens=5" %%I in ('netstat -ano ^| findstr ":%%P" ^| findstr LISTENING') do (
    taskkill /PID %%I /F >nul 2>&1
  )
)
echo Done.
