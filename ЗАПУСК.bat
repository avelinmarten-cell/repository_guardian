@echo off
title TuderDev Asset Guard
chcp 65001 >nul
cd /d "%~dp0"
set "PYTHONIOENCODING=utf-8"

set "PY_EXE="
if exist ".venv\Scripts\python.exe" (
    set "PY_EXE=.venv\Scripts\python.exe"
) else (
    where python >nul 2>nul
    if not errorlevel 1 (
        set "PY_EXE=python"
    ) else (
        where py >nul 2>nul
        if not errorlevel 1 set "PY_EXE=py"
    )
)

if "%PY_EXE%"=="" (
    echo [ERROR] Python not found! Install Python 3.8+ or create .venv.
    pause
    exit /b 1
)

if "%~1"=="" (
    "%PY_EXE%" "%~dp0launcher.py"
) else (
    "%PY_EXE%" "%~dp0launcher.py" %*
    echo.
    pause
)
