@echo off
title Business Card Generator - Qodora
cd /d "%~dp0"
echo ============================================
echo   Business Card Generator - Qodora
echo ============================================
where python >nul 2>nul
if errorlevel 1 (
  echo Python not found. Install Python 3.10+ from https://www.python.org/downloads/
  echo Tick "Add python.exe to PATH" during install, then run this file again.
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  echo Creating virtual environment...
  python -m venv .venv
)
echo Installing dependencies...
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt
echo.
echo Starting server at http://127.0.0.1:5000
echo Keep this window open. Press Ctrl+C to stop.
start "" http://127.0.0.1:5000
.venv\Scripts\python.exe app.py
pause
