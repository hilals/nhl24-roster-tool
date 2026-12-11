#!/usr/bin/env sh
# NHL 24 Roster Editor - starts the local editor and opens it in your browser (Linux and macOS; Windows uses run_gui.bat).
cd "$(dirname "$0")" || exit 1

PY=$(command -v python3 || command -v python)
if [ -z "$PY" ]; then
  echo "Python was not found. Install Python 3.10 or newer with your package manager (for example: sudo apt install python3 python3-venv)"
  echo "or from https://www.python.org/downloads/ and run this file again."
  exit 1
fi
if ! "$PY" -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)"; then
  echo "Python 3.10 or newer is needed; found: $("$PY" --version 2>&1)"
  exit 1
fi

# lz4 and xxhash: use the system ones when present, else a private copy in .venv (distros that mark their Python as
# "externally managed" refuse a plain pip install, so the helpers go into the project's own virtual environment).
if ! "$PY" -c "import lz4, xxhash" 2>/dev/null; then
  if [ ! -x .venv/bin/python ]; then
    "$PY" -m venv .venv || { echo "Could not create .venv. On Debian/Ubuntu install it with: sudo apt install python3-venv"; exit 1; }
  fi
  PY=.venv/bin/python
  "$PY" -c "import lz4, xxhash" 2>/dev/null || "$PY" -m pip install lz4 xxhash || exit 1
fi

"$PY" tool/gui/server.py "$@"
