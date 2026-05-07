#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
SERVICE_NAME="sara-biogenetica.service"
TARGET="/etc/systemd/system/${SERVICE_NAME}"

echo "Instalando ${SERVICE_NAME}..."
sudo cp deploy/${SERVICE_NAME} "$TARGET"
sudo systemctl daemon-reload
sudo systemctl enable --now ${SERVICE_NAME}
sudo systemctl status ${SERVICE_NAME} --no-pager --lines=20 || true

echo
 echo "Serviço instalado. A aplicação deve responder em: http://127.0.0.1:8000/biogenetica"
