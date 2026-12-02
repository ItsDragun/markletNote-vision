@echo off
setlocal enabledelayedexpansion
title System Utility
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
"!RUN_PY!" -c "import llama_cpp, requests, keyboard, mss, PIL, winocr; exit(0)" >nul 2>&1
if !ERRORLEVEL! EQU 0 set "VENV_OK=1"

if "!VENV_OK!"=="0" (
    echo [*] Setting up environment for this computer...
    call "%~dp0install_dependencies.bat"
    if exist "%~dp0..\runtime\python.exe" set "RUN_PY=%~dp0..\runtime\python.exe"
)

:run_assistant
"!RUN_PY!" helper.py %*
set "EXIT_CODE=%ERRORLEVEL%"

if "%EXIT_CODE%"=="0" exit /b 0

echo.
echo [!] Assistant stopped unexpectedly (code %EXIT_CODE%).
echo [*] Automatically restarting overlay assistant in 1 second...
timeout /t 1 /nobreak >nul
"!RUN_PY!" helper.py --restarting %*
set "EXIT_CODE=%ERRORLEVEL%"
if "%EXIT_CODE%"=="0" exit /b 0
goto run_assistant
