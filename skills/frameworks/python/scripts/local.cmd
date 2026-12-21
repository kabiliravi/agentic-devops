@echo off
setlocal DisableDelayedExpansion
echo [1/3] Windows host %COMPUTERNAME%
ver
whoami
set "answer="
set /p "answer=Confirm hostname or Enter to cancel: "
setlocal EnableDelayedExpansion
if /i not "!answer!"=="!COMPUTERNAME!" exit /b 1
endlocal
echo [2/3] Checking Python 3.11+ with TLS
call "%~dp0probe.cmd"
if not errorlevel 1 exit /b 0
echo [1] Install for current user  [2] All users  [0] Cancel
choice /c 120 /n /m "Scope > "
if errorlevel 3 exit /b 1
if errorlevel 2 goto machine
if not errorlevel 1 exit /b 1
set "scope=user"
goto plan
:machine
powershell.exe -NoProfile -Command "if (-not ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { exit 1 }"
if errorlevel 1 (
    echo Reopen as an authorized administrator using Run as administrator, then retry.
    exit /b 42
)
set "scope=machine"
:plan
where winget.exe >nul 2>&1
if errorlevel 1 (
    echo WinGet unavailable. Use the signed python.org installer.
    exit /b 1
)
echo [3/3] %COMPUTERNAME% ^| winget install --id Python.Python.3.13 --exact --source winget --scope %scope%
echo Uses disk and network. PATH and associations may change. Confirm approval and backup.
echo Uninstall may leave settings behind.
set "answer="
set /p "answer=Type INSTALL %COMPUTERNAME% to proceed: "
setlocal EnableDelayedExpansion
if not "!answer!"=="INSTALL !COMPUTERNAME!" exit /b 1
endlocal
winget.exe install --id Python.Python.3.13 --exact --source winget --scope %scope%
if errorlevel 1 exit /b 1
call "%~dp0probe.cmd"
if errorlevel 1 (
    echo Unverified. Check again in a fresh login.
    exit /b 1
)
exit /b 0
