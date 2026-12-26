#!/bin/sh
# Local run: fills nothing in — reads your .env. Open http://127.0.0.1:8000
cd "$(dirname "$0")"
exec uvicorn backend.app:app --host 127.0.0.1 --port 8000 "$@"
