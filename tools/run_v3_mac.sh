#!/usr/bin/env bash
# Start u-FIR (API + UI v3) on macOS or Linux: http://localhost:8000/ (landing page) and http://localhost:8000/app/ (the app).
# Usage: tools/run_v3_mac.sh [store]          store defaults to demo2; the New FIR upload flow (switch new_fir) is on.
# First time only: python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
# Starting never resets or changes a store. Stop with Ctrl+C.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python
[ -x "$PY" ] || { echo "No .venv found. Run: python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt"; exit 1; }
export UFIR_STORE="${1:-demo2}"
export UFIR_FEATURES_ON="${UFIR_FEATURES_ON:-new_fir}"
echo "u-FIR: store $UFIR_STORE, switches on: $UFIR_FEATURES_ON -> http://localhost:8000/app/"
( sleep 3; command -v open >/dev/null && open "http://localhost:8000/app/" ) >/dev/null 2>&1 &
exec "$PY" -m uvicorn src.api.main:app --host 127.0.0.1 --port 8000
