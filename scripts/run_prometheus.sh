#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# Download (if needed) and run the Prometheus server binary.
#
# Usage:
#   chmod +x scripts/run_prometheus.sh
#   ./scripts/run_prometheus.sh
# ─────────────────────────────────────────────────────────────────────────────
set -euo pipefail

VERSION="2.52.0"
ARCH="linux-amd64"
TARBALL="prometheus-${VERSION}.${ARCH}.tar.gz"
DOWNLOAD_URL="https://github.com/prometheus/prometheus/releases/download/v${VERSION}/${TARBALL}"
INSTALL_DIR="./bin/prometheus_server"
BINARY="${INSTALL_DIR}/prometheus"
CONFIG="monitoring/prometheus/prometheus.yml"
DATA_DIR="/tmp/prometheus_data"
PORT=9090

mkdir -p "${INSTALL_DIR}" "${DATA_DIR}"

# ── Download binary if not present ───────────────────────────────────────────
if [ ! -f "${BINARY}" ]; then
  echo "[prometheus] Binary not found. Downloading v${VERSION}..."
  curl -L "${DOWNLOAD_URL}" -o "/tmp/${TARBALL}"
  tar -xzf "/tmp/${TARBALL}" -C /tmp
  cp "/tmp/prometheus-${VERSION}.${ARCH}/prometheus"  "${INSTALL_DIR}/"
  cp "/tmp/prometheus-${VERSION}.${ARCH}/promtool"    "${INSTALL_DIR}/"
  chmod +x "${BINARY}" "${INSTALL_DIR}/promtool"
  echo "[prometheus] Installed to ${INSTALL_DIR}/"
fi

echo "────────────────────────────────────────"
echo "  Prometheus v${VERSION}"
echo "  UI  → http://localhost:${PORT}"
echo "  Config: ${CONFIG}"
echo "────────────────────────────────────────"

exec "${BINARY}" \
  --config.file="${CONFIG}" \
  --storage.tsdb.path="${DATA_DIR}" \
  --web.listen-address=":${PORT}" \
  --web.enable-lifecycle \
  --web.enable-admin-api \
  --log.level=info