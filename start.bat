@echo off
cd /d "%~dp0"
echo Starting JobPilot AI Backend (http://127.0.0.1:8000)...
start "JobPilot Backend" /D "%~dp0backend" cmd /k "python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000"
timeout /t 2 /nobreak >nul
echo Starting JobPilot AI Dashboard (http://localhost:5173)...
start "JobPilot Dashboard" /D "%~dp0frontend" cmd /k "npm run dev"
echo.
echo Two terminal windows have been launched. Wait 3-5 seconds, then open:
echo   http://localhost:5173
pause
