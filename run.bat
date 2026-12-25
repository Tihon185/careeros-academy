@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set "ROOT=%CD%"
title CareerOS Academy Launcher

echo.
echo ============================================================
echo   CareerOS Academy - Windows launcher
echo ============================================================
echo.

REM Check Node.js 22.
where node >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Node.js is not installed.
  echo Install Node.js 22 LTS, then run this file again.
  echo https://nodejs.org/
  pause
  exit /b 1
)
for /f "delims=" %%V in ('node -p "process.versions.node.split('.')[0]"') do set "NODE_MAJOR=%%V"
if not "%NODE_MAJOR%"=="22" (
  echo [ERROR] CareerOS requires Node.js 22.x. Detected major version: %NODE_MAJOR%.
  echo Install Node.js 22 LTS, then run this file again.
  pause
  exit /b 1
)

REM Prefer Python 3.12, but also support Python 3.13.
set "PYTHON_LAUNCHER="
py -3.12 --version >nul 2>nul
if not errorlevel 1 set "PYTHON_LAUNCHER=py -3.12"
if not defined PYTHON_LAUNCHER (
  py -3.13 --version >nul 2>nul
  if not errorlevel 1 set "PYTHON_LAUNCHER=py -3.13"
)
if not defined PYTHON_LAUNCHER (
  echo [ERROR] Python 3.12 or 3.13 was not found through the Windows py launcher.
  echo Install Python 3.12 or 3.13 and enable the Python Launcher option.
  echo https://www.python.org/downloads/
  echo.
  echo Detected Python installations, if any:
  py --list
  pause
  exit /b 1
)
echo [INFO] Using %PYTHON_LAUNCHER%.

REM Create a private local env file only once. Never overwrite an existing one.
if not exist ".env" (
  copy ".env.example" ".env" >nul
  echo [FIRST RUN] Created .env from .env.example.
  echo Fill in your Supabase URL, publishable key, secret key and Owner email.
  echo The secret key stays on this computer and must never be committed or shared.
  start "" notepad "%ROOT%\.env"
  echo.
  echo Save .env, close Notepad, then double-click run.bat again.
  pause
  exit /b 0
)

REM Stop when the example placeholders have not been replaced.
findstr /C:"YOUR_PROJECT_REF" /C:"REPLACE_ME" /C:"you@example.com" ".env" >nul
if not errorlevel 1 (
  echo [ERROR] .env still contains example placeholders.
  start "" notepad "%ROOT%\.env"
  echo Replace the example values with your Supabase project settings.
  pause
  exit /b 1
)

echo [1/3] Preparing Python environment...
if not exist ".venv\Scripts\python.exe" (
  %PYTHON_LAUNCHER% -m venv .venv
  if errorlevel 1 (
    echo [ERROR] Could not create the Python virtual environment.
    pause
    exit /b 1
  )
)
".venv\Scripts\python.exe" -m pip install -r "backend\requirements-dev.txt" --disable-pip-version-check
if errorlevel 1 (
  echo [ERROR] Backend dependency installation failed.
  pause
  exit /b 1
)

echo.
echo [2/3] Installing frontend dependencies...
call npm install --no-audit --no-fund
if errorlevel 1 (
  echo [ERROR] Frontend dependency installation failed.
  pause
  exit /b 1
)

echo.
echo [3/3] Starting CareerOS services...
start "CareerOS Backend - port 10000" "%ComSpec%" /k ""%ROOT%\.venv\Scripts\python.exe" -m uvicorn app.main:app --reload --app-dir "%ROOT%\backend" --host 127.0.0.1 --port 10000"
start "CareerOS Frontend - port 5173" "%ComSpec%" /k "cd /d ""%ROOT%"" && npm run dev"

echo.
echo Backend:  http://127.0.0.1:10000/api/health
echo Website:  http://localhost:5173
echo.
echo Two service windows will stay open while CareerOS is running.
echo Close those two windows to stop the local application.
timeout /t 5 /nobreak >nul
start "" "http://localhost:5173"
echo Browser opened. This launcher window can now be closed.
exit /b 0
