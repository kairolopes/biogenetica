#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [ -f .sara.pid ]; then
  PID=$(cat .sara.pid)
  kill "$PID" 2>/dev/null || true
  rm -f .sara.pid
fi
pkill -f "python3 app/server.py" 2>/dev/null || true
sleep 1
if python3 - <<'PY' >/dev/null 2>&1
from urllib.request import urlopen
try:
    with urlopen('http://127.0.0.1:8000/biogenetica/health', timeout=2) as r:
        raise SystemExit(0)
except Exception:
    raise SystemExit(1)
PY
then
  echo "Não consegui encerrar totalmente a Sara Exoma Platform."
  exit 1
fi

echo "Sara Exoma Platform encerrada."
