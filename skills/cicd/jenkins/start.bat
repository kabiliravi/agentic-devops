@echo off
where py >nul 2>&1
if errorlevel 1 (
  python -B "%~dp0scripts\workflow.py"
) else (
  py -3 -B "%~dp0scripts\workflow.py"
)
