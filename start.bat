@echo off
setlocal enabledelayedexpansion
title MarkletNote - Launcher
cd /d "%~dp0"

:menu
cls
echo =======================================================
echo     MarkletNote - Study & Practice Assistant
echo =======================================================
if exist "%~dp0runtime\python.exe" (
    echo   Status: [READY] Standalone Offline Portable Runtime
) else (
    echo   Status: [ONLINE / SYSTEM PYTHON]
)
echo =======================================================
echo.
echo   [1] Start Screen Assistant     (Select Exam Subject & Launch Overlay)
echo   [2] Pure AI Chat               (Interactive chat in CMD)
echo   [3] Test Practice Query with Notes (RAG test)
echo   [4] Download / Check AI Model  (Active GGUF model)
echo   [5] Verify Offline Setup       (Check dependencies & model)
echo   [6] Settings & Model Manager   (Top 50 models, hotkeys, prompt)
echo   [7] Open Theory CBT Simulator  (Livestock & Aquaculture Exam)
echo   [8] Open Multiple-Choice CBT   (Livestock & Chemistry Exam)
echo   [9] Create Desktop Shortcut    (1-Click Desktop Launcher)
echo   [0] Exit
echo.
echo =======================================================
set /p choice="Select an option [Default 1]: "
if "%choice%"=="" set "choice=1"

if "%choice%"=="7" (
    start "" "%~dp0test\theory_test.html"
    goto :menu
)
if "%choice%"=="8" (
    start "" "%~dp0test\test.html"
    goto :menu
)
if "%choice%"=="9" (
    call "%~dp0Setup.bat" --shortcut-only
    goto :menu
)

if "%choice%"=="1" (
    call "%~dp0utility\run.bat"
    goto :menu
)
if "%choice%"=="2" (
    call "%~dp0utility\chat.bat"
    goto :menu
)
if "%choice%"=="3" (
    call "%~dp0utility\test_chat.bat"
    goto :menu
)
if "%choice%"=="4" (
    call "%~dp0utility\download_model.bat"
    goto :menu
)
if "%choice%"=="5" (
    call "%~dp0utility\install_dependencies.bat"
    goto :menu
)
if "%choice%"=="6" (
    call "%~dp0utility\settings.bat"
    goto :menu
)
if "%choice%"=="0" exit /b 0

goto :menu
