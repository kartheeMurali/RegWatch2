@echo off
setlocal enabledelayedexpansion

echo === RegWatch One-Shot Setup & Launch ===
cd /d "%~dp0"

if not exist "venv\Scripts\python.exe" (
    echo [1/5] Creating Python virtual environment...
    python -m venv venv
) else (
    echo [1/5] Python venv already exists.
)

if not exist "venv\Scripts\uvicorn.exe" (
    echo [2/5] Installing Python dependencies...
    call venv\Scripts\pip.exe install -r api\requirements.txt
) else (
    echo [2/5] Python dependencies already installed.
)

echo [3/5] Generating sample PDFs and seeding database...
set PYTHONPATH=%~dp0
venv\Scripts\python.exe scripts\generate_samples.py
venv\Scripts\python.exe -m api.seed

if not exist "web\node_modules" (
    echo [4/5] Installing frontend Node dependencies...
    pushd web
    call npm install
    popd
) else (
    echo [4/5] Frontend node_modules already exists.
)

echo [5/5] Starting RegWatch API (port 8000) and Web UI (port 3000)...
start "RegWatch API" cmd /k "cd /d %~dp0 && venv\Scripts\uvicorn.exe api.main:app --host 0.0.0.0 --port 8000 --reload"
start "RegWatch Web" cmd /k "cd /d %~dp0web && npm run dev"

echo RegWatch is starting!
echo   Web UI:  http://localhost:3000
echo   API Docs: http://localhost:8000/docs
endlocal
