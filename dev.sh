#!/bin/bash
set -e

echo "Starting Ecommerce Agentic Analytics (AG-UI)..."

# Backend
echo "→ Installing Python dependencies..."
cd backend
python3 -m venv .venv 2>/dev/null || true
source .venv/bin/activate
pip install -q -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000 --reload &
BACKEND_PID=$!
echo "  Backend running on http://localhost:8000 (PID $BACKEND_PID)"

# Frontend
cd ../frontend
echo "→ Installing Node dependencies..."
npm install --silent
echo "→ Starting Next.js..."
npm run dev &
FRONTEND_PID=$!
echo "  Frontend running on http://localhost:3001 (PID $FRONTEND_PID)"

echo ""
echo "Dashboard: http://localhost:3001"
echo "API docs:  http://localhost:8000/docs"
echo ""
echo "Press Ctrl+C to stop both servers."

trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; echo 'Stopped.'" INT TERM
wait
