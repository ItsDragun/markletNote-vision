@echo off
title MarkletNote - Visual & Diagram CBT Exam
cd /d "%~dp0"
echo [*] Opening Visual & Diagram CBT Exam in your default browser...
start "" "%~dp0diagram_test.html"
exit /b 0
