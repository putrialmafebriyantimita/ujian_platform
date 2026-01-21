@echo off
title Django Ujian Platform - Auto Server
echo ========================================
echo    UJIAN PLATFORM - AUTO SERVER
echo ========================================
echo.
echo Starting Django development server...
echo.

cd /d "C:\Users\putri\ujian_platform"

:start
echo [%time%] Starting server...
python manage.py runserver

if %errorlevel% neq 0 (
    echo.
    echo Server stopped or error occurred!
    echo Press any key to restart server...
    echo Or close this window to exit.
    pause >nul
    goto start
)

echo.
echo Server stopped normally.
pause