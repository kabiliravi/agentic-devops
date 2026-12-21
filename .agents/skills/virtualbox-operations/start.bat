@echo off
setlocal DisableDelayedExpansion
rem Use installed Python directly, even when PowerShell scripts are restricted.
set "runtime="
for %%P in (py.exe python.exe python3.exe) do (
    if not "%%~$PATH:P"=="" (
        call :probe "%%~$PATH:P"
        if defined runtime goto run
    )
)
for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*" "%ProgramFiles%\Python3*") do for %%P in ("%%~fD\python.exe") do (
    if exist "%%~fP" (
        call :probe "%%~fP"
        if defined runtime goto run
    )
)
echo Python 3.8+ with TLS required. If PowerShell setup is blocked, install approved Python on PATH and retry.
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

:probe
if /i "%~dp1"=="%LOCALAPPDATA%\Microsoft\WindowsApps\" exit /b 1
set "prefix="
if /i "%~nx1"=="py.exe" set "prefix=-3"
"%~1" %prefix% -B -E -s -c "import sys, ssl; sys.exit(sys.version_info < (3, 8))" >nul 2>&1
if not errorlevel 1 set "runtime=%~1"
exit /b

:run
"%runtime%" %prefix% -B -E -s "%~dp0scripts\workflow.py" %*
exit /b %errorlevel%
