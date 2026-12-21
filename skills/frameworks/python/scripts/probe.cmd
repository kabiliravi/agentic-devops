@echo off
setlocal DisableDelayedExpansion
for %%P in (py.exe python.exe python3.exe) do if not "%%~$PATH:P"=="" (
    call :probe "%%~$PATH:P"
    if not errorlevel 1 goto ready
)
for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*" "%ProgramFiles%\Python3*") do if exist "%%~fD\python.exe" (
    call :probe "%%~fD\python.exe"
    if not errorlevel 1 goto ready
)
exit /b 1
:probe
if /i "%~dp1"=="%LOCALAPPDATA%\Microsoft\WindowsApps\" exit /b 1
set "exe=%~1"
set "prefix="
if /i "%~nx1"=="py.exe" set "prefix=-3"
"%exe%" %prefix% -I -B -c "import sys,ssl;sys.exit(sys.version_info < (3,11))" >nul 2>&1
exit /b %errorlevel%
:ready
echo READY ^| "%exe%"
"%exe%" %prefix% --version
exit /b 0
