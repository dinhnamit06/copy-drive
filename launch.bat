@echo off
echo ========================================
echo     Vibe Tool - Cloud Manager
echo ========================================
echo.
echo Khoi dong Server...
cd /d "%~dp0"
python -m uvicorn server:app --host 0.0.0.0 --port 8000 --reload
pause
