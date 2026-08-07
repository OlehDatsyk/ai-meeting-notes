#!/bin/bash
# =============================================================================
# AI Meeting Notes - macOS Startup Script
# Creates a virtual environment (if missing), installs dependencies,
# verifies environment variables, and launches the application.
#
# Tip: if double-clicking doesn't work, right-click this file in Finder,
# choose "Open With > Terminal", or run: chmod +x "Start App (Mac).command"
# =============================================================================

set -e
cd "$(dirname "$0")"

echo "====================================================================="
echo "  AI Meeting Notes - Starting Application (Was made by Oleh Datsyk)"
echo "====================================================================="
echo ""

# --- Check Python is installed ---
if ! command -v python3 &> /dev/null; then
    echo "[ERROR] python3 was not found."
    echo "Please install Python 3.11+ from https://www.python.org/downloads/"
    echo "or via Homebrew: brew install python"
    read -p "Press Enter to exit..."
    exit 1
fi

# --- Create virtual environment if it doesn't exist ---
if [ ! -d "venv" ]; then
    echo "[1/4] Creating virtual environment..."
    python3 -m venv venv
else
    echo "[1/4] Virtual environment already exists, skipping creation."
fi

# --- Activate virtual environment ---
source venv/bin/activate

# --- Install dependencies ---
echo "[2/4] Installing dependencies from requirements.txt..."
python -m pip install --upgrade pip > /dev/null
pip install -r requirements.txt

# --- Verify .env file exists ---
echo "[3/4] Checking environment configuration..."
if [ ! -f ".env" ]; then
    echo "[WARNING] No .env file found. Copying .env.example to .env"
    cp .env.example .env
    echo "Please edit the .env file and add your OPENAI_API_KEY, then re-run this script."
    open -e .env 2>/dev/null || nano .env
    read -p "Press Enter to exit..."
    exit 0
fi

if grep -q "OPENAI_API_KEY=sk-your-openai-api-key-here" .env; then
    echo "[WARNING] OPENAI_API_KEY still has its placeholder value in .env"
    echo "AI analysis and report generation will not work until you set a real key."
fi

# --- Launch the application ---
echo "[4/4] Launching AI Meeting Notes at http://127.0.0.1:3002 ..."
echo "Press CTRL+C to stop the server."
echo ""
uvicorn app:app --host 0.0.0.0 --port 3002
