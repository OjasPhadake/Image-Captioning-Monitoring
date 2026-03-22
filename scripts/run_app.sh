#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# Start the ImageCap Streamlit application.
# Metrics will be exposed automatically on METRICS_PORT (default 8000).
#
# Usage:
#   chmod +x scripts/run_app.sh
#   ./scripts/run_app.sh
# ─────────────────────────────────────────────────────────────────────────────
set -euo pipefail

# Load .env if present
if [ -f .env ]; then
  export $(grep -v '^#' .env | xargs)
fi

STREAMLIT_PORT="${STREAMLIT_PORT:-8501}"
METRICS_PORT="${METRICS_PORT:-8000}"

echo "────────────────────────────────────────"
echo "  ImageCap — AI Image Captioning"
echo "  Streamlit  → http://localhost:${STREAMLIT_PORT}"
echo "  /metrics   → http://localhost:${METRICS_PORT}/metrics"
echo "────────────────────────────────────────"

streamlit run app/main.py \
  --server.port "${STREAMLIT_PORT}" \
  --server.headless true \
  --browser.gatherUsageStats false