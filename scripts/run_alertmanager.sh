#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# Download (if needed) and run the AlertManager binary.
#
# Usage:
#   chmod +x scripts/run_alertmanager.sh
#   ./scripts/run_alertmanager.sh
# ─────────────────────────────────────────────────────────────────────────────
set -euo pipefail

VERSION="0.27.0"
ARCH="linux-amd64"
TARBALL="alertmanager-${VERSION}.${ARCH}.tar.gz"
DOWNLOAD_URL="https://github.com/prometheus/alertmanager/releases/download/v${VERSION}/${TARBALL}"
INSTALL_DIR="./bin/alertmanager_server"
BINARY="${INSTALL_DIR}/alertmanager"
CONFIG="monitoring/alertmanager/alertmanager.yml"
DATA_DIR="/tmp/alertmanager_data"
PORT=9093

mkdir -p "${INSTALL_DIR}" "${DATA_DIR}"

# ── Download binary if not present ───────────────────────────────────────────
if [ ! -f "${BINARY}" ]; then
  echo "[alertmanager] Binary not found. Downloading v${VERSION}..."
  curl -L "${DOWNLOAD_URL}" -o "/tmp/${TARBALL}"
  tar -xzf "/tmp/${TARBALL}" -C /tmp
  cp "/tmp/alertmanager-${VERSION}.${ARCH}/alertmanager"  "${INSTALL_DIR}/"
  cp "/tmp/alertmanager-${VERSION}.${ARCH}/amtool"        "${INSTALL_DIR}/"
  chmod +x "${BINARY}" "${INSTALL_DIR}/amtool"
  echo "[alertmanager] Installed to ${INSTALL_DIR}/"
fi

echo "────────────────────────────────────────"
echo "  AlertManager v${VERSION}"
echo "  UI  → http://localhost:${PORT}"
echo "  Config: ${CONFIG}"
echo "────────────────────────────────────────"

exec "${BINARY}" \
  --config.file="${CONFIG}" \
  --storage.path="${DATA_DIR}" \
  --web.listen-address=":${PORT}" \
  --log.level=info