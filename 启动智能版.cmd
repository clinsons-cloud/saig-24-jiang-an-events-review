@echo off
cd /d "%~dp0"
where py >nul 2>nul
if not errorlevel 1 (
 py -3 -B serve.py --open
) else (
 python -B serve.py --open
)
if errorlevel 1 pause
