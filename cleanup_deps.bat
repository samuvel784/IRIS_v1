@echo off
chcp 65001 >nul
title IRIS — Cleanup Dependencies
echo =============================================
echo  IRIS — Remove All Dependencies
echo =============================================
echo.

setlocal enabledelayedexpansion

set /p confirm="Remove all IRIS packages and virtual environment? (y/N): "
if /i not "!confirm!"=="Y" (
    echo Cancelled.
    pause
    exit /b 0
)

cd /d "%~dp0"

if exist requirements.txt (
    echo Uninstalling packages...
    pip uninstall -r requirements.txt -y >nul 2>&1
    echo [OK] Packages uninstalled
)

if exist .venv\ (
    rmdir /s /q .venv
    echo [DEL] .venv\
)

echo Cleaning pip cache...
pip cache purge >nul 2>&1
echo [OK] Pip cache cleared

for /d /r . %%d in (__pycache__) do @if exist "%%d" (
    rmdir /s /q "%%d"
    echo [DEL] %%d
)

echo.
echo Done. All dependencies removed.
echo To reinstall, double-click install.bat
pause
