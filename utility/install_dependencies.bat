@echo off
setlocal enabledelayedexpansion
title MarkletNote - Dependency & Environment Setup
cd /d "%~dp0"

echo =======================================================
echo     MarkletNote - Portable Offline Environment Setup
echo =======================================================
echo.

set "UTILITY_DIR=%~dp0"
set "PROJECT_ROOT=%~dp0.."
set "WHEELS_DIR=%~dp0wheels"
set "RUNTIME_DIR=%PROJECT_ROOT%\runtime"
set "RUNTIME_PY=%RUNTIME_DIR%\python.exe"

:: ---------------------------------------------------------
:: 1. Check for bundled portable runtime (Primary & Recommended)
:: ---------------------------------------------------------
if exist "!RUNTIME_PY!" (
    echo [*] Located bundled portable Python runtime: !RUNTIME_PY!
    set "RUN_PY=!RUNTIME_PY!"
    goto :runtime_found
)

:: ---------------------------------------------------------
:: 2. Fallback: Check .venv or System Python if runtime is absent
:: ---------------------------------------------------------
set "VENV_DIR=%PROJECT_ROOT%\.venv"
set "VENV_PY=%VENV_DIR%\Scripts\python.exe"
if exist "!VENV_PY!" (
    "!VENV_PY!" -c "import sys; exit(0)" >nul 2>&1
    if !ERRORLEVEL! EQU 0 (
        echo [*] Using local virtual environment: !VENV_PY!
        set "RUN_PY=!VENV_PY!"
        goto :runtime_found
    )
)

:: Locate system Python
set "SYS_PY="
where python >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    python -c "import sys; exit(0)" >nul 2>&1
    if !ERRORLEVEL! EQU 0 set "SYS_PY=python"
)

if "!SYS_PY!"=="" (
    where py >nul 2>&1
    if %ERRORLEVEL% EQU 0 (
        py -3 -c "import sys; exit(0)" >nul 2>&1
        if !ERRORLEVEL! EQU 0 set "SYS_PY=py -3"
    )
)

if "!SYS_PY!"=="" (
    if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" set "SYS_PY=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
    if exist "%LOCALAPPDATA%\Programs\Python\Python311\python.exe" set "SYS_PY=%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
    if exist "%LOCALAPPDATA%\Programs\Python\Python314\python.exe" set "SYS_PY=%LOCALAPPDATA%\Programs\Python\Python314\python.exe"
)

if "!SYS_PY!"=="" (
    echo [ERROR] No Python runtime found in this folder or on this system.
    echo Please make sure the 'runtime' directory is present in the MarkletNote folder.
    echo.
    pause
    exit /b 1
)

set "RUN_PY=!SYS_PY!"

:runtime_found
echo [*] Testing Python interpreter: !RUN_PY!
!RUN_PY! --version

:: ---------------------------------------------------------
:: 3. Ensure VC++ and OpenMP runtime DLLs are placed
:: ---------------------------------------------------------
echo [*] Verifying Visual C++ and OpenMP libraries...
call :copy_vc_dlls

:: ---------------------------------------------------------
:: 4. Verify / Install offline packages
:: ---------------------------------------------------------
echo [*] Verifying offline packages...
set "PKG_OK=0"
!RUN_PY! -c "import llama_cpp, requests, keyboard, mss, PIL, winocr; exit(0)" >nul 2>&1
if !ERRORLEVEL! EQU 0 (
    set "PKG_OK=1"
    echo [OK] All core packages already installed and working.
    goto :verify_done
)

echo [*] Installing missing packages from offline wheels folder...
if exist "!WHEELS_DIR!" (
    !RUN_PY! -m pip install --no-index --find-links="!WHEELS_DIR!" llama_cpp_python requests keyboard mss pillow winocr diskcache jinja2 markupsafe --no-warn-script-location
    call :copy_vc_dlls
) else (
    echo [!] Wheels directory not found: !WHEELS_DIR!
)

:verify_done
:: Re-copy DLLs into llama_cpp lib directory
call :copy_vc_dlls

:: ---------------------------------------------------------
:: 5. Final Verification
:: ---------------------------------------------------------
echo.
echo =======================================================
echo [*] Running full offline self-test...
!RUN_PY! -c "import llama_cpp, requests, keyboard, mss, PIL, winocr, tkinter; print('[SUCCESS] Offline verification passed! All modules loaded.')"
if %ERRORLEVEL% EQU 0 (
    echo =======================================================
    echo.
    echo MarkletNote is 100%% offline-ready!
    echo You can transfer this folder to any Windows computer via USB flash drive.
    echo It will start immediately without requiring internet or Python.
    echo =======================================================
) else (
    echo.
    echo [ERROR] Verification failed. Review the output above.
)

pause
exit /b %ERRORLEVEL%

:copy_vc_dlls
:: Copy bundled DLLs into runtime root and llama_cpp lib folder
if exist "!WHEELS_DIR!\vcruntime140.dll" (
    if exist "!RUNTIME_DIR!" (
        copy /y "!WHEELS_DIR!\vcruntime140.dll" "!RUNTIME_DIR!\" >nul 2>&1
        copy /y "!WHEELS_DIR!\vcruntime140_1.dll" "!RUNTIME_DIR!\" >nul 2>&1
        copy /y "!WHEELS_DIR!\msvcp140.dll" "!RUNTIME_DIR!\" >nul 2>&1
        if exist "!WHEELS_DIR!\vcomp140.dll" copy /y "!WHEELS_DIR!\vcomp140.dll" "!RUNTIME_DIR!\" >nul 2>&1
    )
    if exist "!RUNTIME_DIR!\Lib\site-packages\llama_cpp\lib" (
        copy /y "!WHEELS_DIR!\vcruntime140.dll" "!RUNTIME_DIR!\Lib\site-packages\llama_cpp\lib\" >nul 2>&1
        copy /y "!WHEELS_DIR!\vcruntime140_1.dll" "!RUNTIME_DIR!\Lib\site-packages\llama_cpp\lib\" >nul 2>&1
        copy /y "!WHEELS_DIR!\msvcp140.dll" "!RUNTIME_DIR!\Lib\site-packages\llama_cpp\lib\" >nul 2>&1
        if exist "!WHEELS_DIR!\vcomp140.dll" copy /y "!WHEELS_DIR!\vcomp140.dll" "!RUNTIME_DIR!\Lib\site-packages\llama_cpp\lib\" >nul 2>&1
    )
    if exist "!PROJECT_ROOT!\.venv\Lib\site-packages\llama_cpp\lib" (
        copy /y "!WHEELS_DIR!\vcruntime140.dll" "!PROJECT_ROOT!\.venv\Lib\site-packages\llama_cpp\lib\" >nul 2>&1
        copy /y "!WHEELS_DIR!\vcruntime140_1.dll" "!PROJECT_ROOT!\.venv\Lib\site-packages\llama_cpp\lib\" >nul 2>&1
        copy /y "!WHEELS_DIR!\msvcp140.dll" "!PROJECT_ROOT!\.venv\Lib\site-packages\llama_cpp\lib\" >nul 2>&1
        if exist "!WHEELS_DIR!\vcomp140.dll" copy /y "!WHEELS_DIR!\vcomp140.dll" "!PROJECT_ROOT!\.venv\Lib\site-packages\llama_cpp\lib\" >nul 2>&1
    )
)
exit /b 0
