@echo off
cd /d "%~dp0"
title Push MarkletNote to GitHub
echo ========================================================
echo   Pushing MarkletNote to https://github.com/ItsDragun/markletNote
echo ========================================================
echo.
echo If prompted, please sign in with your GitHub credentials in the browser/terminal.
echo.
git push -u origin main
echo.
if %ERRORLEVEL% EQU 0 (
    echo [*] Successfully pushed all code to GitHub!
) else (
    echo [!] Push failed or cancelled. If the remote repository has divergent commits, run:
    echo     git pull --rebase origin main
    echo     git push -u origin main
)
echo.
pause
