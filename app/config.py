"""
Central configuration for the A5 Observability app.
All ports, paths, and model settings live here.
"""

import os

# --- Ports ---
STREAMLIT_PORT = int(os.getenv("STREAMLIT_PORT", 8501))
METRICS_PORT   = int(os.getenv("METRICS_PORT", 8000))   # Prometheus /metrics endpoint

# --- Model ---
# Swap to "nlpconnect/vit-gpt2-image-captioning" if BLIP is too heavy on your CPU
MODEL_NAME = os.getenv("MODEL_NAME", "Salesforce/blip-image-captioning-base")

# --- Paths ---
UPLOAD_DIR = os.getenv("UPLOAD_DIR", "/tmp/a5_uploads")
MAX_ZIP_SIZE_MB = int(os.getenv("MAX_ZIP_SIZE_MB", 50))

# --- Bulk processing ---
BULK_BATCH_SIZE = int(os.getenv("BULK_BATCH_SIZE", 4))   # images processed in one batch

# --- Misc ---
APP_TITLE = "ImageCap · AI Captioning"
APP_VERSION = "1.0.0"