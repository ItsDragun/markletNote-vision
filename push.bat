@echo off
cd /d "%~dp0"
title Push MarkletNote to GitHub
echo ======================================================================
echo           MarkletNote GitHub Sync - https://github.com/ItsDragun/markletNote
echo ======================================================================
echo.
echo Choose an option:
echo   [1] Pull and Rebase remote changes, then Push (Recommended)
echo   [2] Force Push (Overwrites remote if it only has an initial GitHub README)
echo   [3] Standard Push
echo.
set /p CHOICE="Enter choice (1, 2, or 3): "

if "%CHOICE%"=="1" (
    echo.
    echo [*] Fetching and rebasing from origin/main...
    git pull origin main --rebase --allow-unrelated-histories
    echo.
    echo [*] Pushing to origin/main...
    git push -u origin main
) else if "%CHOICE%"=="2" (
    echo.
    echo [*] Force pushing local repository to origin/main...
    git push -u origin main --force
) else (
    echo.
    echo [*] Pushing to origin/main...
    git push -u origin main
)

echo.
if %ERRORLEVEL% EQU 0 (
    echo [SUCCESS] Everything is now pushed to GitHub!
) else (
    echo [!] Push had an issue. If rebase had conflicts, resolve them or choose Option 2.
)
echo.
pause
