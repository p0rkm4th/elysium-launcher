@echo off
setlocal
title Elysium Setup
echo.
echo Welcome to Elysium. Setup checks Python and Brave, then opens your setup wizard.
echo If Windows asks for permission to install a prerequisite, review and approve it.
echo Existing Elysium app files are safely updated or repaired. Your personal and browser data stay intact.
echo.
set "ELYSIUM_SETUP_DIR=%~dp0"
if not exist "%~dp0install-public.py" (
  echo Extract all files from the Elysium ZIP before running Setup.
  pause
  exit /b 1
)
powershell.exe -NoLogo -NoProfile -Command "$ErrorActionPreference='Stop'; $p=(Get-Command python.exe -All -ErrorAction SilentlyContinue | Where-Object {$_.Source -notlike '*\WindowsApps\*'} | Select-Object -First 1).Source; if(!$p){$py=Get-Command py.exe -ErrorAction SilentlyContinue; if($py){$p=(& $py.Source -3 -c 'import sys; print(sys.executable)' 2>$null | Select-Object -Last 1)}}; if($p -and (Test-Path -LiteralPath $p)){& $p -c 'import sys; sys.exit(0 if sys.version_info >= (3,9) else 1)';if($LASTEXITCODE -ne 0){$p=$null}}; if(!$p -or !(Test-Path -LiteralPath $p)){if(!(Get-Command winget.exe -ErrorAction SilentlyContinue)){try{Add-AppxPackage -RegisterByFamilyName -MainPackage Microsoft.DesktopAppInstaller_8wekyb3d8bbwe}catch{}; if(!(Get-Command winget.exe -ErrorAction SilentlyContinue)){$a=Join-Path $env:TEMP ('elysium-appinstaller-'+[guid]::NewGuid()+'.msixbundle');try{Invoke-WebRequest -UseBasicParsing 'https://aka.ms/getwinget' -OutFile $a;$sig=Get-AuthenticodeSignature -LiteralPath $a;if($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch '(^|,\s*)CN=Microsoft Corporation(,|$)'){throw 'App Installer signature verification failed'};Add-AppxPackage -Path $a}finally{Remove-Item -LiteralPath $a -Force -ErrorAction SilentlyContinue}}}; $w=Get-Command winget.exe -ErrorAction SilentlyContinue; if(!$w){throw 'Install App Installer from Microsoft Store, then retry'}; & $w.Source install --id Python.Python.3.13 --exact --source winget --scope user --accept-source-agreements; $p=Join-Path $env:LOCALAPPDATA 'Programs\Python\Python313\python.exe';if(!(Test-Path -LiteralPath $p)){throw 'Python installation did not complete'}}; & $p (Join-Path $env:ELYSIUM_SETUP_DIR 'install-public.py'); if($LASTEXITCODE -ne 0){throw 'Setup did not finish. Read the message above and retry.'}"
if errorlevel 1 (
  echo.
  echo Setup stopped. See the reason above. You can safely retry after fixing it.
  pause
  exit /b 1
)
echo.
echo Setup is ready. Follow the welcome wizard in Brave.
exit /b 0
