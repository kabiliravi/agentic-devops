@echo off
setlocal DisableDelayedExpansion
if /I "%~1"=="-Catalog" goto catalog
if /I "%~1"=="-SelectTarget" goto target
python -B "%~dp0.agents\skills\cicd\github\scripts\cli.py" --on-target
exit /b %errorlevel%
:target
python -B "%~dp0.agents\skills\cicd\github\scripts\cli.py"
exit /b %errorlevel%
:catalog
python -B "%~dp0.agents\skills\common\catalog.py"
exit /b %errorlevel%
