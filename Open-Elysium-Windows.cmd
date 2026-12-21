@echo off
setlocal
where py.exe >nul 2>&1
if not errorlevel 1 (
  py -3 "%~dp0start_launcher.py"
  if errorlevel 1 pause
  exit /b
)
where python.exe >nul 2>&1
if not errorlevel 1 (
  python.exe "%~dp0start_launcher.py"
  if errorlevel 1 pause
  exit /b
)
echo Install Python 3 using the Elysium README, then try again.
pause
exit /b 1
