#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# Download (if needed) and run node_exporter on port 9100.
#
# Usage:
#   chmod +x node_exporter/run_node_exporter.sh
#   ./node_exporter/run_node_exporter.sh
# ─────────────────────────────────────────────────────────────────────────────
set -euo pipefail

VERSION="1.8.1"
ARCH="linux-amd64"
TARBALL="node_exporter-${VERSION}.${ARCH}.tar.gz"
DOWNLOAD_URL="https://github.com/prometheus/node_exporter/releases/download/v${VERSION}/${TARBALL}"
INSTALL_DIR="./node_exporter/bin"
BINARY="${INSTALL_DIR}/node_exporter"

mkdir -p "${INSTALL_DIR}"

if [ ! -f "${BINARY}" ]; then
  echo "[node_exporter] Binary not found. Downloading v${VERSION}..."
  curl -L "${DOWNLOAD_URL}" -o "/tmp/${TARBALL}"
  tar -xzf "/tmp/${TARBALL}" -C /tmp
  cp "/tmp/node_exporter-${VERSION}.${ARCH}/node_exporter" "${BINARY}"
  chmod +x "${BINARY}"
  echo "[node_exporter] Installed to ${BINARY}"
fi

echo "[node_exporter] Starting on port 9100..."
exec "${BINARY}" \
  --web.listen-address=":9100" \
  --collector.filesystem.mount-points-exclude="^/(sys|proc|dev|host|etc)($$|/)" \
  --collector.disable-defaults \
  --collector.cpu \
  --collector.meminfo \
  --collector.filesystem \
  --collector.diskstats \
  --collector.netdev \
  --collector.loadavg \
  --collector.uname