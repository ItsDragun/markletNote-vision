@echo off
setlocal enabledelayedexpansion
title MarkletNote - Vision Model Sandbox
cd /d "%~dp0"

set "RUN_PY="
if exist "%~dp0..\runtime\python.exe" (
    set "RUN_PY=%~dp0..\runtime\python.exe"
) else if exist "%~dp0..\.venv\Scripts\python.exe" (
    set "RUN_PY=%~dp0..\.venv\Scripts\python.exe"
) else (
    set "RUN_PY=python"
)

"!RUN_PY!" "%~dp0vision_test_server.py" %*
pause
