@echo off
title MarkletNote - Subject Diagram CBT Exams
cd /d "%~dp0"
echo [*] Opening Subject Diagram CBT Hub in your default browser...
start "" "%~dp0subjects\index.html"
exit /b 0
