#!/bin/bash
# Starts Vintage Finder (the "Vintage Finder" app runs this). Leave the window open while you use it.
cd "$(dirname "$0")" || exit 1
printf '\033]0;Vintage Finder\007'

ok() { [ -x .venv/bin/python ] && .venv/bin/python -c "import vintage_finder.search_now, bs4, requests" 2>/dev/null; }
if ! ok; then
  echo "Setting Vintage Finder up again (about a minute)..."
  PY=""
  for c in python3 /usr/local/bin/python3 /opt/homebrew/bin/python3 /Library/Frameworks/Python.framework/Versions/Current/bin/python3; do
    p="$(command -v "$c" 2>/dev/null)" || continue
    if "$p" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; then PY="$p"; break; fi
  done
  if [ -z "$PY" ]; then
    echo "Python 3.10 or newer isn't installed. Get it from https://www.python.org/downloads/ then open Vintage Finder again."
    [ -t 0 ] && read -r -p "Press Enter to close. " _
    exit 1
  fi
  rm -rf .venv && "$PY" -m venv .venv && .venv/bin/python -m pip install --disable-pip-version-check -q -r requirements.txt
  if ! ok; then
    echo "Setup didn't work (see above). Check the internet connection, then open Vintage Finder again."
    [ -t 0 ] && read -r -p "Press Enter to close. " _
    exit 1
  fi
fi

.venv/bin/python -m vintage_finder "$@"
code=$?
if [ "$code" -ne 0 ] && [ "$code" -ne 130 ]; then
  echo ""
  echo "Vintage Finder stopped because of an error (above). Copy it and send it to Claude."
  [ -t 0 ] && read -r -p "Press Enter to close. " _
fi
exit "$code"
