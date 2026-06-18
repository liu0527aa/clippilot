#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

PYTHON_BIN="${PYTHON_BIN:-/opt/homebrew/bin/python3.11}"
if [[ ! -x "$PYTHON_BIN" ]]; then
  echo "Python 3.11 not found at $PYTHON_BIN" >&2
  exit 1
fi

if command -v uv >/dev/null 2>&1; then
  uv venv --python "$PYTHON_BIN"
  source .venv/bin/activate
  uv sync --extra dev
else
  "$PYTHON_BIN" -m venv .venv
  source .venv/bin/activate
  python -m pip install --upgrade pip
  python -m pip install -e .[dev]
fi

export PYTHONPATH="$ROOT_DIR:${PYTHONPATH:-}"
python scripts/seed_demo_assets.py

if command -v npm >/dev/null 2>&1; then
  cd frontend
  npm install
fi

echo "Bootstrap complete. Run: PYTHONPATH=$(pwd) bash scripts/run_dev.sh"
