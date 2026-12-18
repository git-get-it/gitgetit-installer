#!/bin/sh
set -eu
cd "$(dirname "$0")"
here=$(pwd -P)
if [ "$(uname -m)" != x86_64 ] || [ "$(uname -s)" != Linux ]; then
  echo "This release is for Linux x86-64." >&2
  exit 1
fi
if [ "$(id -u)" = 0 ]; then
  echo "Run GitGetIt as a desktop user without sudo." >&2
  exit 1
fi
python=${GITGETIT_SYSTEM_PYTHON:-python3}
if ! "$python" -c 'import sys; assert sys.version_info >= (3,12); import tkinter, venv' 2>/dev/null; then
  echo "Install Python 3.12 or later with venv and Tk. See README.md." >&2
  exit 1
fi
umask 077
version=$("$python" -c 'import sys;print("%d.%d"%sys.version_info[:2])')
venv="${XDG_DATA_HOME:-$HOME/.local/share}/gitgetit/python-$version"
deps="$here/resources/backend/requirements-linux.txt"
if [ ! -x "$venv/bin/python" ] || ! cmp -s "$deps" "$venv/installed-requirements"; then
  echo "Preparing the GitGetIt Python environment..."
  "$python" -m venv "$venv"
  "$venv/bin/python" -m pip install --disable-pip-version-check -r "$deps"
  "$venv/bin/python" -c 'import fastapi, httpx, sqlalchemy, pydantic_settings, keyring.backends.SecretService, uvicorn'
  cp "$deps" "$venv/installed-requirements"
fi
export GITGETIT_PYTHON="$venv/bin/python"
export PYTHONNOUSERSITE=1
if [ -z "${GITHUB_CLIENT_ID:-}" ] && [ -f "$here/resources/client-id" ]; then
  GITHUB_CLIENT_ID=$(cat "$here/resources/client-id")
  export GITHUB_CLIENT_ID
fi
if [ -z "${GITHUB_CLIENT_ID:-}" ]; then
  echo "Set GITHUB_CLIENT_ID to the public client ID of your GitHub App." >&2
  exit 1
fi
exec "$here/gitgetit" "$@"
