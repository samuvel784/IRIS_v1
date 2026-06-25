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
if exist "config\api_keys.enc" goto launch
if exist "config\api_keys.json" (
    findstr /C:"YOUR_GEMINI_API_KEY_HERE" "config\api_keys.json" >nul
    if not errorlevel 1 (
        echo [ERROR] You haven't added your API keys yet.
        echo         Edit config\api_keys.json with your real keys.
        echo         Get Gemini: https://aistudio.google.com/apikey
        echo         Get OpenRouter: https://openrouter.ai/keys
        pause
        exit /b 1
    )
    findstr /C:"YOUR_OPENROUTER_API_KEY_HERE" "config\api_keys.json" >nul
    if not errorlevel 1 (
        echo [ERROR] You haven't added your OpenRouter API key yet.
        echo         Edit config\api_keys.json with your real keys.
        pause
        exit /b 1
    )
    goto launch
)

echo [ERROR] config\api_keys.json not found.
echo         Run install.bat first to generate the config template.
pause
exit /b 1

:launch
echo [OK] Starting IRIS...
echo.

call .venv\Scripts\activate.bat
set PYTHONUTF8=1
python main.py

echo.
echo [INFO] IRIS has stopped.
pause
