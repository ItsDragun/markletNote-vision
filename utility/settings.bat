@echo off
setlocal enabledelayedexpansion
title MarkletNote - Settings & Model Manager
cd /d "%~dp0"

set "RUN_PY="
if exist "%~dp0..\runtime\python.exe" (
    set "RUN_PY=%~dp0..\runtime\python.exe"
) else if exist "%~dp0runtime\python.exe" (
    set "RUN_PY=%~dp0runtime\python.exe"
) else if exist "%~dp0..\.venv\Scripts\python.exe" (
    set "RUN_PY=%~dp0..\.venv\Scripts\python.exe"
) else (
    set "RUN_PY=python"
)

set "VENV_OK=0"
"!RUN_PY!" -c "import tkinter; exit(0)" >nul 2>&1
if !ERRORLEVEL! EQU 0 set "VENV_OK=1"

if "!VENV_OK!"=="0" (
    echo [*] Checking environment...
    call "%~dp0install_dependencies.bat"
    if exist "%~dp0..\runtime\python.exe" set "RUN_PY=%~dp0..\runtime\python.exe"
)

start "" "!RUN_PY!" settings_gui.py %*
exit /b 0
