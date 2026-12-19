#!/usr/bin/env bash
# Starts the API on :8000 and the dashboard on :5173.
set -euo pipefail
cd "$(dirname "$0")"
ROOT="$(pwd)"

cleanup() { echo; echo "Stopping…"; kill 0 2>/dev/null || true; }
trap cleanup EXIT INT TERM

echo "==> Backend"
cd "$ROOT/backend"
if [ ! -d .venv ]; then
  python3 -m venv .venv
  ./.venv/bin/pip install --upgrade pip >/dev/null
  ./.venv/bin/pip install -r requirements.txt
fi
./.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 &

echo "==> Frontend"
cd "$ROOT/frontend"
[ -d node_modules ] || npm install
npm run dev &

sleep 2
echo
echo "  Dashboard : http://localhost:5173"
echo "  API docs  : http://localhost:8000/docs"
echo
echo "Press Ctrl+C to stop both."
wait
