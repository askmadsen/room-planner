#!/usr/bin/env bash
# Starts Room Planner. The first run creates a local Python environment (.venv)
# and installs PySide6 into it; later runs start straight away.
set -e
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
  echo "First run: setting up Python environment (one-time, ~1 minute)…"
  python3 -m venv .venv
  .venv/bin/pip install --quiet --upgrade pip
  .venv/bin/pip install --quiet -r requirements.txt
fi
exec .venv/bin/python src/room_planner.py "$@"
