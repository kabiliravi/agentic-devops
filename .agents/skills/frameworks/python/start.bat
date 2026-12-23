@echo off
setlocal DisableDelayedExpansion
python -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1
if not errorlevel 1 (
    python -B "%~dp0scripts\cli.py"
    goto :eof
)
powershell.exe -NoProfile -Command "if ((Get-ExecutionPolicy) -in 'Restricted','AllSigned') { exit 1 } else { exit 0 }" >nul 2>&1
if not errorlevel 1 (
    powershell.exe -NoLogo -NoProfile -File "%~dp0start.ps1"
    goto :eof
)
:menu
echo.
echo PYTHON / Runtime setup
echo   [1] This Windows machine
echo   [2] Remote host over SSH via Git Bash
echo   [0] Exit
set "selection="
set /p "selection=Choose > "
setlocal EnableDelayedExpansion
if "!selection!"=="1" goto local
if "!selection!"=="2" goto remote
if "!selection!"=="0" exit /b 0
if not defined selection exit /b 0
endlocal
goto menu
:local
endlocal
call "%~dp0scripts\local.cmd"
goto menu
:remote
endlocal
for %%B in ("%ProgramFiles%\Git\bin\bash.exe" "%LocalAppData%\Programs\Git\bin\bash.exe") do if exist "%%~B" (
    "%%~B" "%~dp0start.sh" remote
    goto menu
)
echo Git Bash unavailable. Use an approved PowerShell session or a Unix SSH client.
goto menu
