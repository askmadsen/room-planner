#!/usr/bin/env bash
# Builds dist/RoomPlanner: a single file that runs without Python installed.
# Run it again whenever the code or the templates change.
set -e
cd "$(dirname "$0")"
if [ ! -x .build-venv/bin/python ]; then
  echo "Setting up build tools (one-time)…"
  python3 -m venv .build-venv
  .build-venv/bin/pip install --quiet --upgrade pip
fi
.build-venv/bin/pip install --quiet -r requirements.txt pyinstaller
echo "Building…"
.build-venv/bin/pyinstaller --noconfirm --clean --log-level WARN packaging/RoomPlanner.spec
echo "Checking that it starts…"
./dist/RoomPlanner --selftest
echo
echo "Done: $(pwd)/dist/RoomPlanner  ($(du -h dist/RoomPlanner | cut -f1))"
echo "Send that one file to people. They make it executable once (right-click > Properties >"
echo "'Allow executing', or: chmod +x RoomPlanner) and double-click it."
