@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "RUNPY=%CD%\venv\Scripts\python.exe"
if not exist "%RUNPY%" set "RUNPY=%CD%\.venv\Scripts\python.exe"
if not exist "%RUNPY%" set "RUNPY=%CD%\font-generator-venv\Scripts\python.exe"
if not exist "%RUNPY%" set "RUNPY=python"
"%RUNPY%" -X utf8 advanced_gui.py %*
if errorlevel 1 (
    echo Check dependencies and the message above.
    pause
    exit /b 1
)
