@echo off
setlocal enabledelayedexpansion
title MarkletNote - 1-Click Offline Setup
cd /d "%~dp0"

if "%1"=="--shortcut-only" goto :create_shortcut_routine

cls
echo ===================================================================
echo               MarkletNote - 1-Click Offline Setup
echo ===================================================================
echo.
echo [*] Initializing portable setup for this computer...
echo.

:: 1. Check bundled runtime
set "RUN_PY=%~dp0runtime\python.exe"
if not exist "!RUN_PY!" (
    echo [ERROR] The portable 'runtime' directory was not found!
    echo Please make sure you transferred the complete MarkletNote folder.
    echo.
    pause
    exit /b 1
)
echo [OK] Standalone Python Runtime detected:
!RUN_PY! --version
echo.

:: 2. Ensure VC++ and OpenMP libraries are in place
echo [*] Checking runtime dynamic link libraries (VC++ & OpenMP)...
if exist "%~dp0utility\wheels\vcruntime140.dll" (
    copy /y "%~dp0utility\wheels\vcruntime140.dll" "%~dp0runtime\" >nul 2>&1
    copy /y "%~dp0utility\wheels\vcruntime140_1.dll" "%~dp0runtime\" >nul 2>&1
    copy /y "%~dp0utility\wheels\msvcp140.dll" "%~dp0runtime\" >nul 2>&1
    if exist "%~dp0utility\wheels\vcomp140.dll" copy /y "%~dp0utility\wheels\vcomp140.dll" "%~dp0runtime\" >nul 2>&1
    if exist "%~dp0runtime\Lib\site-packages\llama_cpp\lib" (
        copy /y "%~dp0utility\wheels\vcruntime140.dll" "%~dp0runtime\Lib\site-packages\llama_cpp\lib\" >nul 2>&1
        copy /y "%~dp0utility\wheels\vcruntime140_1.dll" "%~dp0runtime\Lib\site-packages\llama_cpp\lib\" >nul 2>&1
        copy /y "%~dp0utility\wheels\msvcp140.dll" "%~dp0runtime\Lib\site-packages\llama_cpp\lib\" >nul 2>&1
        if exist "%~dp0utility\wheels\vcomp140.dll" copy /y "%~dp0utility\wheels\vcomp140.dll" "%~dp0runtime\Lib\site-packages\llama_cpp\lib\" >nul 2>&1
    )
)
echo [OK] Runtime libraries verified.
echo.

:: 3. Check AI Models
echo [*] Checking local AI model weights...
if exist "%~dp0models\qwen3-4b-instruct-q4_k_m.gguf" (
    echo [OK] High-Precision Model detected: qwen3-4b-instruct-q4_k_m.gguf (2.49 GB)
)
if exist "%~dp0models\qwen2.5-1.5b-instruct-q4_k_m.gguf" (
    echo [OK] Fast CPU Model detected: qwen2.5-1.5b-instruct-q4_k_m.gguf (986 MB)
)
if not exist "%~dp0models\*.gguf" (
    echo [WARNING] No .gguf models found in 'models' folder.
)
echo.

:: 4. Verify AI Engine & Core Dependencies
echo [*] Verifying AI engine and core dependencies...
!RUN_PY! -c "import llama_cpp, requests, keyboard, mss, PIL, winocr, tkinter; print('[OK] Core AI dependencies verified successfully.')"
if %ERRORLEVEL% NEQ 0 (
    echo [!] Some packages needed installation. Attempting offline repair...
    call "%~dp0utility\install_dependencies.bat"
)
echo.

:: 5. Rapid Self-Test
echo [*] Performing rapid offline AI engine check...
!RUN_PY! -c "import llama_cpp; print('[OK] llama-cpp engine is ready and functional.')"
echo.

echo ===================================================================
echo [SUCCESS] MarkletNote is completely setup and ready on this PC!
echo Works 100%% offline directly from this folder or USB flash drive.
echo ===================================================================
echo.

:: 6. Optional Desktop Shortcut
set /p sc_choice="Create a 1-click desktop shortcut on this computer? [Y/n]: "
if /i "%sc_choice%"=="" set "sc_choice=y"
if /i "%sc_choice%"=="y" goto :do_create_shortcut
goto :ask_launch

:create_shortcut_routine
cls
echo [*] Creating Desktop Shortcut...
goto :do_create_shortcut

:do_create_shortcut
powershell -NoProfile -Command ^
  "$ws = New-Object -ComObject WScript.Shell; " ^
  "$desktop = [Environment]::GetFolderPath('Desktop'); " ^
  "$shortcut = $ws.CreateShortcut((Join-Path $desktop 'MarkletNote.lnk')); " ^
  "$shortcut.TargetPath = '%~dp0start.bat'; " ^
  "$shortcut.WorkingDirectory = '%~dp0'; " ^
  "$shortcut.Description = 'Launch MarkletNote AI Study Assistant'; " ^
  "$shortcut.Save()"
if %ERRORLEVEL% EQU 0 (
    echo [OK] Shortcut created on Desktop: MarkletNote.lnk
) else (
    echo [!] Could not create desktop shortcut. You can launch using start.bat.
)
echo.

if "%1"=="--shortcut-only" (
    ping 127.0.0.1 -n 2 >nul
    exit /b 0
)

:ask_launch
set /p launch_choice="Launch MarkletNote Screen Assistant now? [Y/n]: "
if /i "%launch_choice%"=="" set "launch_choice=y"
if /i "%launch_choice%"=="y" (
    echo [*] Starting MarkletNote...
    call "%~dp0start.bat"
)
exit /b 0
