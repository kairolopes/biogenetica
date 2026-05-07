#!/usr/bin/env bash
set -euo pipefail
SERVICE_NAME="sara-biogenetica.service"
sudo systemctl disable --now ${SERVICE_NAME} 2>/dev/null || true
sudo rm -f "/etc/systemd/system/${SERVICE_NAME}"
sudo systemctl daemon-reload
echo "Serviço removido."
