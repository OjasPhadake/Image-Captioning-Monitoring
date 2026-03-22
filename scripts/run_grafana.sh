#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# Download (if needed) and run Grafana as a standalone binary — no sudo needed.
#
# Usage:
#   chmod +x scripts/run_grafana.sh
#   ./scripts/run_grafana.sh
# ─────────────────────────────────────────────────────────────────────────────
set -euo pipefail

VERSION="11.0.0"
ARCH="amd64"
TARBALL="grafana-${VERSION}.linux-${ARCH}.tar.gz"
DOWNLOAD_URL="https://dl.grafana.com/oss/release/${TARBALL}"
INSTALL_DIR="./bin/grafana"
BINARY="${INSTALL_DIR}/bin/grafana"

# All Grafana runtime data stays inside the project — no system dirs touched
DATA_DIR="./bin/grafana_data"
LOGS_DIR="./bin/grafana_logs"
PLUGINS_DIR="./bin/grafana_plugins"
PROVISIONING_DIR="monitoring/grafana/provisioning"
PORT=3001

mkdir -p "${DATA_DIR}" "${LOGS_DIR}" "${PLUGINS_DIR}"

# ── Download binary if not present ───────────────────────────────────────────
if [ ! -f "${BINARY}" ]; then
  echo "[grafana] Binary not found. Downloading v${VERSION} (~100 MB)..."
  curl -fL "${DOWNLOAD_URL}" -o "/tmp/${TARBALL}"
  tar -xzf "/tmp/${TARBALL}" -C ./bin/
  mv "./bin/grafana-v${VERSION}" "${INSTALL_DIR}" 2>/dev/null || \
  mv "./bin/grafana-${VERSION}"  "${INSTALL_DIR}" 2>/dev/null || true
  chmod +x "${BINARY}"
  echo "[grafana] Installed to ${INSTALL_DIR}/"
fi

echo "────────────────────────────────────────"
echo "  Grafana v${VERSION}"
echo "  UI  → http://localhost:${PORT}"
echo "  Login: admin / admin"
echo "────────────────────────────────────────"

exec "${BINARY}" server \
  --homepath="${INSTALL_DIR}" \
  cfg:default.paths.data="${DATA_DIR}" \
  cfg:default.paths.logs="${LOGS_DIR}" \
  cfg:default.paths.plugins="${PLUGINS_DIR}" \
  cfg:default.paths.provisioning="${PROVISIONING_DIR}" \
  cfg:default.server.http_port="${PORT}" \
  cfg:default.server.protocol="http" \
  cfg:default.security.admin_user="admin" \
  cfg:default.security.admin_password="admin" \
  cfg:default.analytics.reporting_enabled="false"