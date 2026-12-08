@echo off
title Bunty Toys - Invoice Review
cd /d "%~dp0"

if not exist "venv\Scripts\python.exe" (
    echo Virtual environment not found.
    echo Please run INSTALL_ONCE.bat first.
    echo.
    pause
    exit /b 1
)

if not exist ".env" (
    echo .env file missing. Ask admin to copy .env with API key.
    echo.
    pause
    exit /b 1
)

venv\Scripts\python.exe review_app.py
if errorlevel 1 (
    echo.
    echo The app closed with an error.
    pause
)
