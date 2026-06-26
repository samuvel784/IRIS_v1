@echo off
chcp 65001 >nul
title IRIS AI
echo =============================================
echo  IRIS AI — Starting...
echo =============================================
echo.

REM ---- Check venv ----
if not exist ".venv\Scripts\activate.bat" (
    echo [ERROR] Virtual environment not found.
    echo         Run install.bat first to set up dependencies.
    pause
    exit /b 1
)

REM ---- Check config ----
if exist "config\api_keys.json" goto launch
if exist "config\api_keys.enc" goto launch

echo [INFO] No API key config found. A setup window will appear after launch.
echo.
goto launch

:launch
echo [OK] Starting IRIS...
echo.

call .venv\Scripts\activate.bat
set PYTHONUTF8=1
python main.py

echo.
echo [INFO] IRIS has stopped.
pause
