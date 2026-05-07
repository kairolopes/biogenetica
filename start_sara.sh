#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p data/exports
URL="http://127.0.0.1:8000/biogenetica"

if python3 - <<'PY' >/dev/null 2>&1
from urllib.request import urlopen
try:
    with urlopen('http://127.0.0.1:8000/biogenetica/health', timeout=2) as r:
        raise SystemExit(0 if r.status == 200 else 1)
except Exception:
    raise SystemExit(1)
PY
then
  echo "Sara Exoma Platform já está rodando em $URL"
  exit 0
fi

nohup python3 app/server.py > .sara.log 2>&1 &
PID=$!
echo "$PID" > .sara.pid
sleep 1

if python3 - <<'PY' >/dev/null 2>&1
from urllib.request import urlopen
try:
    with urlopen('http://127.0.0.1:8000/biogenetica/health', timeout=3) as r:
        raise SystemExit(0 if r.status == 200 else 1)
except Exception:
    raise SystemExit(1)
PY
then
  if command -v xdg-open >/dev/null 2>&1; then
    xdg-open "$URL" >/dev/null 2>&1 || true
  elif command -v open >/dev/null 2>&1; then
    open "$URL" >/dev/null 2>&1 || true
  fi
  echo "Sara Exoma Platform iniciada em $URL (PID $PID)"
  echo "Log: $(pwd)/.sara.log"
else
  echo "Falha ao iniciar Sara Exoma Platform. Veja $(pwd)/.sara.log"
  exit 1
fi
