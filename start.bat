@echo off
setlocal
title MailGenAI Launcher
cd /d "%~dp0"

echo ========================================
echo          MailGenAI Launcher
echo ========================================
echo.

set "PY=%~dp0.venv\Scripts\python.exe"
set "URL=http://127.0.0.1:8000"

if not exist "%PY%" (
    echo ERROR: Virtual environment missing.
    goto failed
)

if not exist ".env" (
    echo ERROR: Configuration file missing.
    goto failed
)

"%PY%" -c "from dotenv import dotenv_values; d=dotenv_values('.env'); exit(0 if all(d.get(k) for k in ['GROQ_API_KEY','GROQ_MODEL','MONGODB_URI','JWT_SECRET_KEY']) else 1)"
if errorlevel 1 (
    echo ERROR: Required configuration missing.
    goto failed
)

cd /d "%~dp0backend"

call :health
if not errorlevel 1 goto ready

echo Starting MailGenAI server...
start "MailGenAI Server" "%PY%" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-use-colors

echo Waiting for server...

for /L %%i in (1,1,30) do (
    timeout /t 1 /nobreak >nul
    call :health
    if not errorlevel 1 goto ready
)

echo ERROR: Server failed to start.
echo Check the server window and internet connection.
goto failed

:health
"%PY%" -c "import httpx; d=httpx.get('http://127.0.0.1:8000/health',timeout=2,trust_env=False).json(); exit(0 if d.get('status')=='ok' and d.get('database')=='ok' else 1)" >nul 2>&1
exit /b %errorlevel%

:ready
echo MailGenAI is ready!
start "" "%URL%"
exit /b 0

:failed
pause
exit /b 1