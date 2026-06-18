#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

if [[ -f ".venv/bin/activate" ]]; then
  source .venv/bin/activate
fi

export PYTHONPATH="$ROOT_DIR:${PYTHONPATH:-}"
python scripts/seed_demo_assets.py >/dev/null

cleanup() {
  pids="$(jobs -p)"
  if [[ -n "$pids" ]]; then
    kill $pids
  fi
}
trap cleanup EXIT INT TERM

uvicorn app.api.main:app --host 0.0.0.0 --port 8100 --reload &
BACKEND_PID=$!

if command -v npm >/dev/null 2>&1 && [[ -f "frontend/package.json" ]]; then
  (
    cd frontend
    npm run dev -- --host 0.0.0.0
  ) &
fi

wait "$BACKEND_PID"
