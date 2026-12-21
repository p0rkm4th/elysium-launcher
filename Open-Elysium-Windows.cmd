@echo off
setlocal
set "entry=%~dp0Elysium\Elysium.html"
if exist "%~dp0Elysium.html" set "entry=%~dp0Elysium.html"
if not exist "%entry%" (
  echo Extract the whole Elysium ZIP, then try again.
  pause
  exit /b 1
)
where pyw.exe >nul 2>&1
if not errorlevel 1 if exist "%~dp0elysium_update.py" start "" pyw.exe -3 "%~dp0elysium_update.py" --channel public
start "" "%entry%"
