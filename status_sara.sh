#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if python3 - <<'PY' >/dev/null 2>&1
from urllib.request import urlopen
try:
    with urlopen('http://127.0.0.1:8000/biogenetica/health', timeout=2) as r:
        raise SystemExit(0 if r.status == 200 else 1)
except Exception:
    raise SystemExit(1)
PY
then
  echo "Sara Exoma Platform está rodando"
  echo "URL: http://127.0.0.1:8000/biogenetica"
  exit 0
fi

echo "Sara Exoma Platform não está rodando"
exit 1
