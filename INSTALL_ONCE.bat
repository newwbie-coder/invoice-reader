@echo off
title Invoice Review - First Time Setup
cd /d "%~dp0"

set "PYTHON_EXE=python"
if exist "%~dp0python_path.bat" (
    call "%~dp0python_path.bat"
)

echo ============================================
echo   Invoice Review System - One Time Setup
echo ============================================
echo.

"%PYTHON_EXE%" --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found.
    echo.
    echo Tried: %PYTHON_EXE%
    echo.
    echo Fix ONE of these:
    echo   1. Install Python from https://www.python.org/downloads/
    echo      and tick "Add python.exe to PATH", then run this again.
    echo.
    echo   2. Copy python_path.bat.example to python_path.bat
    echo      Edit PYTHON_EXE to the full path of python.exe on this PC.
    echo.
    pause
    exit /b 1
)

echo Using Python:
"%PYTHON_EXE%" --version
echo.

if exist "venv\Scripts\python.exe" (
    venv\Scripts\python.exe --version >nul 2>&1
    if errorlevel 1 (
        echo.
        echo [WARNING] The venv folder is from another computer.
        echo Deleting old venv and creating a fresh one for this PC...
        echo.
        rmdir /s /q venv
    )
)

if not exist "venv\Scripts\python.exe" (
    echo Creating virtual environment on this PC...
    "%PYTHON_EXE%" -m venv venv
    if errorlevel 1 (
        echo [ERROR] Could not create venv.
        pause
        exit /b 1
    )
)

echo Installing packages...
call venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 (
    echo.
    echo [ERROR] Package install failed.
    echo If you copied this folder from another PC, delete the "venv" folder
    echo and run this script again.
    echo.
    pause
    exit /b 1
)

if not exist ".env" (
    echo.
    echo [IMPORTANT] .env file not found.
    copy /Y ".env.example" ".env" >nul
    echo Created .env from template.
    echo Ask your admin to paste the GEMINI_API_KEY into .env before use.
    echo.
)

echo.
echo ============================================
echo   Setup complete.
echo   Daily use: double-click START_INVOICE_REVIEW.bat
echo ============================================
echo.
pause
