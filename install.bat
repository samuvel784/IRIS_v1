@echo off
chcp 65001 >nul
title IRIS AI — Installer
echo =============================================
echo  IRIS AI — One-Click Installer
echo =============================================
echo.

REM ---- Check Python ----
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python is not installed or not found in PATH.
    echo         Download Python 3.11 or 3.12 from https://python.org
    pause
    exit /b 1
)

python -c "import sys; exit(0 if sys.version_info >= (3,11) else 1)"
if %errorlevel% neq 0 (
    echo [ERROR] Python 3.11 or higher is required.
    python --version
    pause
    exit /b 1
)
echo [OK] Python: 
python --version

REM ---- Create config template if missing ----
if not exist "config\api_keys.json" (
    echo.
    echo [INFO] Creating config\api_keys.json template...
    if not exist "config" mkdir config
    (
        echo {
        echo     "gemini_api_key": "YOUR_GEMINI_API_KEY_HERE",
        echo     "openrouter_api_key": "YOUR_OPENROUTER_API_KEY_HERE"
        echo }
    ) > config\api_keys.json
    echo.
    echo [WARNING] You must edit config\api_keys.json with real API keys before starting.
    echo           Get Gemini: https://aistudio.google.com/apikey
    echo           Get OpenRouter: https://openrouter.ai/keys
    echo.
)

REM ---- Virtual Environment ----
if exist ".venv\Scripts\activate.bat" (
    echo [INFO] Virtual environment already exists. Updating dependencies...
    call .venv\Scripts\activate.bat
    goto install_deps
)

echo [INFO] Creating virtual environment...
python -m venv .venv
if %errorlevel% neq 0 (
    echo [ERROR] Failed to create virtual environment.
    pause
    exit /b 1
)
echo [OK] Virtual environment created.

call .venv\Scripts\activate.bat

echo [INFO] Upgrading pip...
python -m pip install --upgrade pip >nul
if %errorlevel% neq 0 (
    echo [WARNING] Failed to upgrade pip.
)

:install_deps
echo [INFO] Installing dependencies (this may take several minutes)...
python -m pip install -r requirements.txt
if %errorlevel% neq 0 (
    echo [ERROR] Failed to install dependencies.
    pause
    exit /b 1
)
echo [OK] Dependencies installed.

echo [INFO] Installing Playwright browser...
python -m playwright install chromium
if %errorlevel% neq 0 (
    echo [WARNING] Playwright install failed.
    echo         Run manually: .venv\Scripts\activate ^& playwright install chromium
)

echo.
echo =============================================
echo  INSTALLATION COMPLETE!
echo =============================================
echo.
echo  Next steps:
echo   1. Edit config\api_keys.json with your API keys
echo   2. Double-click start.bat to launch IRIS
echo.
pause
