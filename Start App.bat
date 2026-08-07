@echo off
REM =============================================================================
REM AI Meeting Notes - Windows Startup Script
REM Creates a virtual environment (if missing), installs dependencies,
REM verifies environment variables, and launches the application.
REM =============================================================================

setlocal enabledelayedexpansion
cd /d "%~dp0"

echo =====================================================================
echo   AI Meeting Notes - Starting Application (Was made by Oleh Datsyk)
echo =====================================================================
echo.

REM --- Check Python is installed ---
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python was not found on your PATH.
    echo Please install Python 3.11+ from https://www.python.org/downloads/
    echo and make sure to check "Add Python to PATH" during installation.
    pause
    exit /b 1
)

REM --- Create virtual environment if it doesn't exist ---
if not exist "venv\" (
    echo [1/4] Creating virtual environment...
    python -m venv venv
) else (
    echo [1/4] Virtual environment already exists, skipping creation.
)

REM --- Activate virtual environment ---
call venv\Scripts\activate.bat

REM --- Install dependencies ---
echo [2/4] Installing dependencies from requirements.txt...
python -m pip install --upgrade pip >nul
pip install -r requirements.txt

REM --- Verify .env file exists ---
echo [3/4] Checking environment configuration...
if not exist ".env" (
    echo [WARNING] No .env file found. Copying .env.example to .env
    copy .env.example .env >nul
    echo Please edit the .env file and add your OPENAI_API_KEY, then re-run this script.
    notepad .env
    pause
    exit /b 0
)

findstr /C:"OPENAI_API_KEY=sk-your-openai-api-key-here" .env >nul
if not errorlevel 1 (
    echo [WARNING] OPENAI_API_KEY still has its placeholder value in .env
    echo AI analysis and report generation will not work until you set a real key.
)

REM --- Launch the application ---
echo [4/4] Launching AI Meeting Notes at http://127.0.0.1:3002 ...
echo Press CTRL+C to stop the server.
echo.
uvicorn app:app --host 0.0.0.0 --port 3002

pause
