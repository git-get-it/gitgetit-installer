#!/bin/sh
# Run from a fresh extraction of the native build kit.
set -eu
cd "$(dirname "$0")"
case "$(uname -s)" in
  Linux|Darwin) ;;
  *) echo "Run on Linux x64 or macOS." >&2; exit 1 ;;
esac
python=${GITGETIT_BUILD_PYTHON:-python3}
"$python" -c 'import sys, tkinter; assert sys.version_info >= (3, 12), "Python 3.12+ with Tk required"'
node -e "if (+process.versions.node.split('.')[0] < 24) throw Error('Install Node 24 or later')"
"$python" -m venv build/venv
build/venv/bin/python -m pip install -r packaging/requirements-linux.txt 'pyinstaller>=6.12,<7'
npm ci --prefix frontend
node frontend/node_modules/electron/install.js
npm run build --prefix frontend
GITHUB_CLIENT_ID=$(cat client-id) build/venv/bin/python installers/build_unix.py
