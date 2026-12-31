@echo off
setlocal DisableDelayedExpansion
if /I "%~1"=="-Git" goto git
if /I "%~1"=="-SelectTarget" goto target
:catalog
python -B "%~dp0.agents\skills\common\catalog.py"
exit /b %errorlevel%
:git
python -B "%~dp0.agents\skills\cicd\github\scripts\cli.py" --on-target
exit /b %errorlevel%
:target
python -B "%~dp0.agents\skills\cicd\github\scripts\cli.py"
exit /b %errorlevel%
