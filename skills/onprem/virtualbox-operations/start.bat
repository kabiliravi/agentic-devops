@echo off
setlocal
where powershell.exe >nul 2>&1
if errorlevel 1 goto core
powershell.exe -NoLogo -NoProfile -File "%~dp0start.ps1" %*
exit /b %errorlevel%
:core
where pwsh.exe >nul 2>&1
if errorlevel 1 goto missing
pwsh.exe -NoLogo -NoProfile -File "%~dp0start.ps1" %*
exit /b %errorlevel%
:missing
echo PowerShell is required. See https://learn.microsoft.com/powershell/scripting/install/installing-powershell-on-windows
exit /b 2
