#!/bin/bash
# start.sh — launch both backend and frontend in one command

set -e

ROOT="$(cd "$(dirname "$0")" && pwd)"

echo ""
echo "  ╔══════════════════════════════════╗"
echo "  ║  MetaCheck — Metadata Checker    ║"
echo "  ╚══════════════════════════════════╝"
echo ""

# Backend
echo "→ Installing Python dependencies..."
cd "$ROOT/backend"
pip install -r requirements.txt --quiet

echo "→ Starting FastAPI backend on http://localhost:8000 ..."
uvicorn main:app --host 0.0.0.0 --port 8000 &
BACKEND_PID=$!

# Frontend
echo "→ Installing Node dependencies..."
cd "$ROOT/frontend"
npm install --silent

echo "→ Starting React frontend on http://localhost:3000 ..."
npm run dev &
FRONTEND_PID=$!

echo ""
echo "  Backend:  http://localhost:8000"
echo "  Frontend: http://localhost:3000"
echo "  API docs: http://localhost:8000/docs"
echo ""
echo "  Press Ctrl+C to stop both servers"
echo ""

cleanup() {
  echo ""
  echo "→ Stopping servers..."
  kill $BACKEND_PID $FRONTEND_PID 2>/dev/null
  exit 0
}

trap cleanup INT TERM
wait
