@echo off
title Fix setup - recreate venv on this PC
cd /d "%~dp0"

echo ============================================
echo   Fix: Remove old venv from another PC
echo ============================================
echo.

if exist "venv" (
    echo Deleting old venv folder...
    rmdir /s /q venv
    echo Done.
) else (
    echo No venv folder found - OK.
)

echo.
echo Running fresh install for THIS computer...
echo.
call "%~dp0INSTALL_ONCE.bat"
