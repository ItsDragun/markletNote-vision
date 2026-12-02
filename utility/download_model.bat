@echo off
setlocal enabledelayedexpansion
title Download Qwen3 4B Instruct Model
cd /d "%~dp0"

echo =======================================================
echo Downloading Qwen3-4B-Instruct model (~2.4 GB) directly...
echo No Ollama or external server required!
echo =======================================================
echo.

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
"!RUN_PY!" -c "import requests; exit(0)" >nul 2>&1
if !ERRORLEVEL! EQU 0 set "VENV_OK=1"

if "!VENV_OK!"=="0" (
    echo [*] Checking Python environment...
    call "%~dp0install_dependencies.bat"
    if exist "%~dp0..\runtime\python.exe" set "RUN_PY=%~dp0..\runtime\python.exe"
)

"!RUN_PY!" download_model.py
echo.
pause
