@echo off
setlocal enabledelayedexpansion
title MarkletNote - Settings & Model Manager
cd /d "%~dp0"

set "VENV_PY=%~dp0.venv\Scripts\python.exe"

set "VENV_OK=0"
if exist "!VENV_PY!" (
    "!VENV_PY!" -c "import sys; exit(0)" >nul 2>&1
    if !ERRORLEVEL! EQU 0 set "VENV_OK=1"
)

if "!VENV_OK!"=="0" (
    echo [*] Checking environment...
    call "%~dp0utility\install_dependencies.bat"
)

if exist "!VENV_PY!" (
    set "RUN_PY=!VENV_PY!"
) else (
    set "RUN_PY=python"
)

cd /d "%~dp0utility"
start "" "!RUN_PY!" settings_gui.py %*
exit /b 0
