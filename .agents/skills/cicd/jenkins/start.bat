@echo off
setlocal DisableDelayedExpansion
call :find
if defined runtime goto run
echo Jenkins CLI requires Python 3.11+ with TLS.
set "setup=%~dp0..\..\frameworks\python\start.bat"
if not exist "%setup%" set "setup=%~dp0..\python\start.bat"
if not exist "%setup%" (
    echo Install Python 3.11+ from python.org and retry.
    exit /b 1
)
choice /c YN /n /m "Open the Python setup menu? [Y/N] "
if errorlevel 2 exit /b 1
if not errorlevel 1 exit /b 1
call "%setup%"
call :find
if not defined runtime (
    echo Python still unavailable locally. Retry from a new terminal.
    exit /b 1
)
:run
"%runtime%" %prefix% -B "%~dp0scripts\workflow.py"
exit /b %errorlevel%
:find
set "runtime="
for %%P in (py.exe python.exe python3.exe) do if not "%%~$PATH:P"=="" (
    call :probe "%%~$PATH:P"
    if defined runtime exit /b 0
)
for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*" "%ProgramFiles%\Python3*") do if exist "%%~fD\python.exe" (
    call :probe "%%~fD\python.exe"
    if defined runtime exit /b 0
)
exit /b 1
:probe
if /i "%~dp1"=="%LOCALAPPDATA%\Microsoft\WindowsApps\" exit /b 1
set "prefix="
if /i "%~nx1"=="py.exe" set "prefix=-3"
"%~1" %prefix% -I -B -c "import sys,ssl;sys.exit(sys.version_info < (3,11))" >nul 2>&1
if not errorlevel 1 set "runtime=%~1"
exit /b 0
