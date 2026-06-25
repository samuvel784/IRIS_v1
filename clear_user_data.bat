@echo off
chcp 65001 >nul
title IRIS — Clear User Data
echo =============================================
echo  IRIS — Clear User Data
echo =============================================
echo.

setlocal enabledelayedexpansion

REM ---- Confirm ----
echo [WARNING] This will delete your memory, logs, and API key configuration.
echo.
set /p confirm="Are you sure? Type YES to continue: "
if /i not "!confirm!"=="YES" (
    echo Cancelled.
    pause
    exit /b 0
)

cd /d "%~dp0"
echo.

REM ---- Remove runtime data ----
if exist data\ (
    rmdir /s /q data
    echo [DEL] data\
)

REM ---- Remove memory ----
if exist memory\long_term.json (
    del /q memory\long_term.json
    echo [DEL] memory\long_term.json
)

REM ---- Backup API config instead of deleting ----
if exist config\api_keys.json (
    if not exist config\backup mkdir config\backup
    move config\api_keys.json config\backup\api_keys.json.backup >nul
    echo [BAK] config\api_keys.json moved to config\backup\api_keys.json.backup
)
if exist config\api_keys.enc (
    if not exist config\backup mkdir config\backup
    move config\api_keys.enc config\backup\api_keys.enc.backup >nul
    echo [BAK] config\api_keys.enc moved to config\backup\api_keys.enc.backup
)

REM ---- Pycache ----
for /d /r . %%d in (__pycache__) do @if exist "%%d" (
    rmdir /s /q "%%d"
    echo [DEL] %%d
)

echo.
echo Done. User data cleared. API keys backed up to config\backup\.
pause
