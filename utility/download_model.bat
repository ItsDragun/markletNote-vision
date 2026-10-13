@echo off
setlocal enabledelayedexpansion
title Download Qwen3 4B Instruct Model
cd /d "%~dp0"

echo =======================================================
echo Downloading Qwen3-4B-Instruct model (~2.4 GB) directly...
echo No Ollama or external server required!
echo =======================================================
echo.

set "VENV_PY=%~dp0..\.venv\Scripts\python.exe"

set "VENV_OK=0"
if exist "!VENV_PY!" (
    "!VENV_PY!" -c "import sys; exit(0)" >nul 2>&1
    if !ERRORLEVEL! EQU 0 set "VENV_OK=1"
)

if "!VENV_OK!"=="0" (
    echo [*] Checking Python environment...
    call "%~dp0install_dependencies.bat"
)

if exist "!VENV_PY!" (
    set "RUN_PY=!VENV_PY!"
) else (
    set "RUN_PY=python"
)

"!RUN_PY!" download_model.py
echo.
pause
