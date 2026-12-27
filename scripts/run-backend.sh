#!/usr/bin/env bash
# scripts/run-backend.sh — Backend launcher script for root-level npm run dev

set -e

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV_DIR="$PROJECT_ROOT/backend/.venv"

if [ ! -d "$VENV_DIR" ]; then
  echo ""
  echo "========================================================================"
  echo "❌ [BACKEND ERROR] Python virtual environment missing at backend/.venv"
  echo "Please set up the backend environment first by running:"
  echo "  cd backend && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt"
  echo "========================================================================"
  echo ""
  exit 1
fi

echo "🚀 [BACKEND] Activating virtual environment and starting FastAPI uvicorn..."
source "$VENV_DIR/bin/activate"
cd "$PROJECT_ROOT/backend"
exec uvicorn main:app --reload --host 0.0.0.0 --port 8000
