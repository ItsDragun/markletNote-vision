@echo off
setlocal enabledelayedexpansion
title MarkletNote - Dependency Installer
cd /d "%~dp0"

echo =======================================================
echo     MarkletNote - Portable Dependency Setup
echo =======================================================
echo.

set "UTILITY_DIR=%~dp0"
set "PROJECT_ROOT=%~dp0.."
set "WHEELS_DIR=%~dp0wheels"
set "VENV_DIR=%PROJECT_ROOT%\.venv"
set "VENV_PY=%VENV_DIR%\Scripts\python.exe"

:: ---------------------------------------------------------
:: 1. Find Python executable
:: ---------------------------------------------------------
set "SYS_PY="

where python >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    python -c "import sys; exit(0)" >nul 2>&1
    if !ERRORLEVEL! EQU 0 (
        set "SYS_PY=python"
        goto :python_located
    )
)

where py >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    py -3 -c "import sys; exit(0)" >nul 2>&1
    if !ERRORLEVEL! EQU 0 (
        set "SYS_PY=py -3"
        goto :python_located
    )
)

if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" set "SYS_PY=%LOCALAPPDATA%\Programs\Python\Python312\python.exe" & goto :python_located
if exist "%LOCALAPPDATA%\Programs\Python\Python311\python.exe" set "SYS_PY=%LOCALAPPDATA%\Programs\Python\Python311\python.exe" & goto :python_located
if exist "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" set "SYS_PY=%LOCALAPPDATA%\Programs\Python\Python313\python.exe" & goto :python_located
if exist "%LOCALAPPDATA%\Programs\Python\Python310\python.exe" set "SYS_PY=%LOCALAPPDATA%\Programs\Python\Python310\python.exe" & goto :python_located

if exist "%ProgramFiles%\Python312\python.exe" set "SYS_PY=%ProgramFiles%\Python312\python.exe" & goto :python_located
if exist "%ProgramFiles%\Python311\python.exe" set "SYS_PY=%ProgramFiles%\Python311\python.exe" & goto :python_located
if exist "%ProgramFiles%\Python313\python.exe" set "SYS_PY=%ProgramFiles%\Python313\python.exe" & goto :python_located
if exist "%ProgramFiles%\Python310\python.exe" set "SYS_PY=%ProgramFiles%\Python310\python.exe" & goto :python_located

:python_missing
echo [ERROR] Python was not found on this computer.
echo.
echo Please install Python 3.11 or 3.12 64-bit from:
echo   https://www.python.org/downloads/
echo.
echo CRITICAL: Ensure you check the box:
echo   "Add python.exe to PATH" during installation.
echo.
pause
exit /b 1

:python_located
echo [*] Located Python: !SYS_PY!
!SYS_PY! --version

:: ---------------------------------------------------------
:: 2. Verify 64-bit architecture
:: ---------------------------------------------------------
!SYS_PY! -c "import struct, sys; sys.exit(0 if struct.calcsize('P') == 8 else 1)" >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo.
    echo [ERROR] 32-bit Python detected.
    echo The local AI engine requires 64-bit Python.
    echo Please install 64-bit Python from:
    echo   https://www.python.org/downloads/
    echo.
    pause
    exit /b 1
)
echo [*] Architecture check: 64-bit confirmed.

:: ---------------------------------------------------------
:: 3. Create or verify Project Virtual Environment (.venv)
:: ---------------------------------------------------------
:: If .venv was copied from another laptop, paths will be invalid. Test and clean up if broken.
if exist "!VENV_PY!" (
    "!VENV_PY!" -c "import sys; exit(0)" >nul 2>&1
    if !ERRORLEVEL! NEQ 0 (
        echo [*] Detected .venv copied from another computer. Rebuilding for this PC...
        rmdir /s /q "!VENV_DIR!" >nul 2>&1
    )
)

if not exist "!VENV_PY!" (
    echo.
    echo [*] Creating isolated virtual environment in .venv...
    !SYS_PY! -m venv "!VENV_DIR!"
)

if not exist "!VENV_PY!" (
    echo [!] Retrying venv creation with ensurepip...
    !SYS_PY! -m ensurepip --default-pip >nul 2>&1
    !SYS_PY! -m venv "!VENV_DIR!"
)

if not exist "!VENV_PY!" (
    echo [WARNING] Could not create .venv. Falling back to system Python.
    set "RUN_PY=!SYS_PY!"
) else (
    echo [*] Virtual environment ready: !VENV_DIR!
    set "RUN_PY=!VENV_PY!"
)

:: ---------------------------------------------------------
:: 3.5 Check / Auto-Install Visual C++ 2015-2022 x64 Runtime
:: ---------------------------------------------------------
echo.
echo [*] Checking Microsoft Visual C++ 2015-2022 x64 Runtime...
if exist "%SystemRoot%\System32\vcruntime140_1.dll" (
    echo [OK] Visual C++ 2015-2022 x64 Runtime detected.
    goto :vc_check_done
)

echo =======================================================
echo  [ACTION REQUIRED] Visual C++ Runtime Missing
echo =======================================================
echo  The local AI engine requires Microsoft Visual C++ 2015-2022
echo  x64 Redistributable (vcruntime140_1.dll).
echo.
echo  Downloading official 1-click installer:
echo    https://aka.ms/vs/17/release/vc_redist.x64.exe
echo =======================================================

set "VCREDIST_EXE=%TEMP%\vc_redist.x64.exe"
curl -L -s -o "!VCREDIST_EXE!" "https://aka.ms/vs/17/release/vc_redist.x64.exe" 2>nul
if not exist "!VCREDIST_EXE!" (
    powershell -Command "Invoke-WebRequest -Uri 'https://aka.ms/vs/17/release/vc_redist.x64.exe' -OutFile '%TEMP%\vc_redist.x64.exe'" >nul 2>&1
)

if exist "!VCREDIST_EXE!" (
    echo [*] Launching Visual C++ installer...
    echo     Please click 'Install' or 'Repair' if prompted.
    start /wait "" "!VCREDIST_EXE!" /passive /norestart
    if not exist "%SystemRoot%\System32\vcruntime140_1.dll" (
        start /wait "" "!VCREDIST_EXE!"
    )
)

if exist "%SystemRoot%\System32\vcruntime140_1.dll" (
    echo [OK] Visual C++ Runtime installed successfully!
) else (
    echo.
    echo [WARNING] Visual C++ Runtime was not installed.
    echo Please manually download and install it from:
    echo   https://aka.ms/vs/17/release/vc_redist.x64.exe
    echo.
)

:vc_check_done

:: ---------------------------------------------------------
:: 3.8 Check for GPU Hardware (NVIDIA CUDA)
:: ---------------------------------------------------------
set "HAS_NVIDIA=0"
where nvidia-smi >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    set "HAS_NVIDIA=1"
    echo [OK] Dedicated NVIDIA GPU detected via nvidia-smi.
) else (
    powershell -NoProfile -Command "Get-CimInstance Win32_VideoController | Select-Object -ExpandProperty Name" 2>nul | findstr /i "NVIDIA GeForce RTX GTX" >nul 2>&1
    if !ERRORLEVEL! EQU 0 (
        set "HAS_NVIDIA=1"
        echo [OK] Dedicated NVIDIA GPU detected via Windows Video Controller.
    )
)

:: ---------------------------------------------------------
:: 4. Install llama-cpp-python (GPU if available, else CPU)
:: ---------------------------------------------------------
echo.
echo [*] Checking llama-cpp-python...
set "LLAMA_OK=0"

:: First try copying bundled VC++ DLLs if llama_cpp is already present in venv
call :copy_vc_dlls

!RUN_PY! -c "import os, sys; from pathlib import Path; p = Path(sys.executable).parent.parent / 'Lib' / 'site-packages' / 'nvidia'; [os.add_dll_directory(str(s/'bin')) for s in p.iterdir() if (s/'bin').exists()] if p.exists() else None; import llama_cpp" >nul 2>&1
if !ERRORLEVEL! EQU 0 (
    set "LLAMA_OK=1"
    echo [*] llama-cpp-python is already working.
    goto :llama_done
)

if "!HAS_NVIDIA!"=="1" (
    echo [*] Laptop has NVIDIA GPU. Installing CUDA-accelerated engine...
    !RUN_PY! -m pip install nvidia-cuda-runtime-cu12 nvidia-cublas-cu12 --no-warn-script-location
    !RUN_PY! -c "import sys; from pathlib import Path; p = Path(sys.executable).parent.parent / 'Lib' / 'site-packages' / 'sitecustomize.py'; p.write_text('import os, sys\nfrom pathlib import Path\nif sys.platform == \"win32\":\n    try:\n        v = Path(sys.executable).parent.parent / \"Lib\" / \"site-packages\" / \"nvidia\"\n        if v.exists():\n            for s in v.iterdir():\n                b = s / \"bin\"\n                if b.exists():\n                    os.add_dll_directory(str(b))\n                    os.environ[\"PATH\"] = str(b) + os.pathsep + os.environ.get(\"PATH\", \"\")\n    except Exception: pass\n', encoding='utf-8')" >nul 2>&1
    !RUN_PY! -m pip install llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cu124 --no-warn-script-location
    call :copy_vc_dlls
    !RUN_PY! -c "import llama_cpp; print('GPU Offload:', llama_cpp.llama_supports_gpu_offload())" >nul 2>&1
    if !ERRORLEVEL! EQU 0 (
        set "LLAMA_OK=1"
        echo [OK] GPU Acceleration activated successfully!
        goto :llama_done
    )
    echo [!] GPU acceleration wheel setup failed, falling back to CPU...
)

if exist "!WHEELS_DIR!\llama_cpp_python-0.3.35-py3-none-win_amd64.whl" (
    echo [*] Installing from local bundled wheel (CPU)...
    !RUN_PY! -m pip install "!WHEELS_DIR!\llama_cpp_python-0.3.35-py3-none-win_amd64.whl" --no-warn-script-location
    call :copy_vc_dlls
    !RUN_PY! -c "import llama_cpp" >nul 2>&1
    if !ERRORLEVEL! EQU 0 (
        set "LLAMA_OK=1"
        goto :llama_done
    )
)

echo [*] Downloading pre-compiled wheel from GitHub release...
!RUN_PY! -m pip install "https://github.com/abetlen/llama-cpp-python/releases/download/v0.3.35/llama_cpp_python-0.3.35-py3-none-win_amd64.whl" --no-warn-script-location
call :copy_vc_dlls
!RUN_PY! -c "import llama_cpp" >nul 2>&1
if !ERRORLEVEL! EQU 0 (
    set "LLAMA_OK=1"
    goto :llama_done
)

echo [*] Trying wheel index fallback (CPU)...
!RUN_PY! -m pip install llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu --no-warn-script-location
call :copy_vc_dlls
!RUN_PY! -c "import llama_cpp" >nul 2>&1
if !ERRORLEVEL! EQU 0 (
    set "LLAMA_OK=1"
    goto :llama_done
)

echo [*] Trying basic (no-AVX) fallback wheel...
!RUN_PY! -m pip install llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/basic --no-warn-script-location
call :copy_vc_dlls
!RUN_PY! -c "import llama_cpp" >nul 2>&1
if !ERRORLEVEL! EQU 0 (
    set "LLAMA_OK=1"
    goto :llama_done
)

:llama_done
if "!LLAMA_OK!"=="0" (
    echo.
    echo =======================================================
    echo  [DIAGNOSTIC] Exact error when importing llama-cpp-python:
    echo =======================================================
    !RUN_PY! -c "import os, sys; from pathlib import Path; p = Path(sys.executable).parent.parent / 'Lib' / 'site-packages' / 'nvidia'; [os.add_dll_directory(str(s/'bin')) for s in p.iterdir() if (s/'bin').exists()] if p.exists() else None; import llama_cpp"
    echo =======================================================
    echo.
    if not exist "%SystemRoot%\System32\vcruntime140_1.dll" (
        echo [!] Microsoft Visual C++ 2015-2022 x64 Redistributable is missing!
        echo     llama.dll requires vcruntime140_1.dll to run.
        echo.
        echo     Please install it from the official Microsoft link:
        echo       https://aka.ms/vs/17/release/vc_redist.x64.exe
        echo.
    )
    echo [ERROR] Failed to initialize llama-cpp-python.
    echo Note: If using Python 3.13 or 3.14, install Python 3.11 or 3.12 64-bit:
    echo   https://www.python.org/downloads/
    echo pause
    exit /b 1
)
echo [OK] llama-cpp-python is ready.

:: ---------------------------------------------------------
:: 5. Install Core Dependencies (requests, keyboard, mss, pillow, winocr)
:: ---------------------------------------------------------
echo.
echo [*] Installing core packages (requests, keyboard, mss, pillow, winocr)...
if exist "!WHEELS_DIR!" (
    !RUN_PY! -m pip install requests keyboard mss pillow winocr --find-links="!WHEELS_DIR!" --no-warn-script-location
) else (
    !RUN_PY! -m pip install requests keyboard mss pillow winocr --no-warn-script-location
)

:: ---------------------------------------------------------
:: 6. Ensure VC++ Runtime DLLs are bundled in llama_cpp
:: ---------------------------------------------------------
!RUN_PY! -c "import sys, os, shutil; mod = sys.modules.get('llama_cpp') or __import__('llama_cpp'); lib_dir = os.path.join(os.path.dirname(mod.__file__), 'lib'); wheels_dir = sys.argv[1] if len(sys.argv) > 1 else ''; [shutil.copy2(os.path.join(wheels_dir, dll), os.path.join(lib_dir, dll)) for dll in ['vcruntime140.dll', 'vcruntime140_1.dll', 'msvcp140.dll'] if os.path.exists(os.path.join(wheels_dir, dll)) and not os.path.exists(os.path.join(lib_dir, dll))]" "!WHEELS_DIR!" >nul 2>&1

:: ---------------------------------------------------------
:: 7. Final Verification
:: ---------------------------------------------------------
echo.
echo =======================================================
echo [*] Verifying all installed packages...
!RUN_PY! -c "import llama_cpp, requests, keyboard, mss, PIL, winocr; print('[SUCCESS] All dependencies loaded and ready to use!')"
if !ERRORLEVEL! EQU 0 (
    echo =======================================================
    echo.
    echo MarkletNote is ready.
    echo.
    echo Available scripts in utility:
    echo   - download_model.bat  [Download ~2.4GB AI model]
    echo   - chat.bat            [Pure AI chat]
    echo   - test_chat.bat       [Practice question test with notes]
    echo   - run.bat             [Screen reader assistant]
    echo =======================================================
) else (
    echo.
    echo [ERROR] One or more dependencies failed verification.
    echo Please review the errors printed above.
)
pause
exit /b %ERRORLEVEL%

:copy_vc_dlls
if exist "!WHEELS_DIR!\vcruntime140_1.dll" (
    if exist "!VENV_DIR!\Lib\site-packages\llama_cpp\lib" (
        copy /y "!WHEELS_DIR!\vcruntime140.dll" "!VENV_DIR!\Lib\site-packages\llama_cpp\lib\" >nul 2>&1
        copy /y "!WHEELS_DIR!\vcruntime140_1.dll" "!VENV_DIR!\Lib\site-packages\llama_cpp\lib\" >nul 2>&1
        copy /y "!WHEELS_DIR!\msvcp140.dll" "!VENV_DIR!\Lib\site-packages\llama_cpp\lib\" >nul 2>&1
    )
)
exit /b 0
