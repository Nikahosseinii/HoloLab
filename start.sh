#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if ! python3 -c 'import sys; sys.exit(sys.version_info < (3,10))' 2>/dev/null; then
  echo "Use Ubuntu 22.04 or newer with Python 3.10 or newer. See README.md."
  exit 1
fi
if [[ ! -x .venv/bin/python ]] || ! .venv/bin/python -m pip --version >/dev/null 2>&1; then
  python3 -m venv .venv || {
    echo "In Ubuntu run: sudo apt update && sudo apt install -y python3-venv"
    echo "Then run bash start.sh again."
    exit 1
  }
fi
if [[ ! -f .venv/installed.txt ]] || ! cmp -s requirements.txt .venv/installed.txt; then
  .venv/bin/python -m pip install --disable-pip-version-check -r requirements.txt
  cp requirements.txt .venv/installed.txt
fi
echo "Open http://localhost:8000 in your Windows browser when startup completes."
echo "Keep this window open. To stop the server, press Ctrl+C."
exec .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
