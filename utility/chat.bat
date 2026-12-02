@echo off
setlocal enabledelayedexpansion
title MarkletNote - Pure AI Chat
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
"!RUN_PY!" -c "import llama_cpp; exit(0)" >nul 2>&1
if !ERRORLEVEL! EQU 0 set "VENV_OK=1"

if "!VENV_OK!"=="0" (
    echo [*] Setting up environment for this computer...
    call "%~dp0install_dependencies.bat"
    if exist "%~dp0..\runtime\python.exe" set "RUN_PY=%~dp0..\runtime\python.exe"
)

"!RUN_PY!" chat.py %*
if %ERRORLEVEL% NEQ 0 (
    echo.
    echo [ERROR] Process exited with code %ERRORLEVEL%.
    pause
)
