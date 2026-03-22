"""
All Prometheus metric definitions for the ImageCap application.

Metric inventory
────────────────
Counters (9)
  imagecap_images_processed_total        – images captioned, by mode
  # imagecap_errors_total                  – errors, by mode + error_type
  imagecap_requests_total                – all requests received
  imagecap_zip_files_processed_total     – ZIP files received in bulk mode
  imagecap_bytes_processed_total         – total image bytes processed
  imagecap_captions_generated_total      – captions actually produced
  imagecap_model_reloads_total           – number of model reload events
  imagecap_unsupported_format_total      – unsupported file format rejections
  imagecap_retries_total                 – inference retries attempted

Gauges (8)
  imagecap_active_requests               – in-flight requests right now
  imagecap_model_load_duration_seconds   – how long the model took to load
  imagecap_memory_usage_bytes            – RSS of this process
  imagecap_last_inference_latency_seconds– last observed inference time
  imagecap_bulk_queue_size               – images still waiting in bulk job
  imagecap_model_loaded                  – 1 if model is loaded, 0 otherwise
  imagecap_uptime_seconds                – seconds since app started
  imagecap_last_error_timestamp          – unix timestamp of last error

Histograms (4)
  imagecap_inference_latency_seconds     – per-image inference time
  imagecap_image_size_bytes              – size of uploaded images
  imagecap_caption_generation_seconds   – time to generate caption text only
  imagecap_bulk_images_per_zip           – how many images were in each ZIP

Summaries (4)
  imagecap_caption_length_chars          – caption text length
  imagecap_bulk_batch_processing_seconds – full bulk batch wall-clock time
  imagecap_image_width_pixels            – width of processed images
  imagecap_image_height_pixels           – height of processed images
"""

import os
import threading
import time

import psutil
from prometheus_client import (
    Counter, Gauge, Histogram, Summary,
    start_http_server,
)

_START_TIME = time.time()

# ── Counters ──────────────────────────────────────────────────────────────────

IMAGES_PROCESSED = Counter(
    "imagecap_images_processed_total",
    "Total images successfully captioned.",
    ["mode", "client_ip", "session_id"],
)

# ERRORS_TOTAL = Counter(
#     "imagecap_errors_total",
#     "Total errors during processing.",
#     ["mode", "error_type", "client_ip", "session_id"],
# )

REQUESTS_TOTAL = Counter(
    "imagecap_requests_total",
    "Total caption requests received.",
    ["mode", "client_ip", "session_id"],
)

ZIP_FILES_PROCESSED = Counter(
    "imagecap_zip_files_processed_total",
    "Total ZIP files submitted for bulk processing.",
    ["client_ip", "session_id"],
)

BYTES_PROCESSED = Counter(
    "imagecap_bytes_processed_total",
    "Cumulative bytes of image data processed.",
    ["mode"],
)

CAPTIONS_GENERATED = Counter(
    "imagecap_captions_generated_total",
    "Total captions actually produced (excludes errored requests).",
    ["mode", "session_id"],
)

MODEL_RELOADS = Counter(
    "imagecap_model_reloads_total",
    "Number of times the model was reloaded into memory.",
)

UNSUPPORTED_FORMAT = Counter(
    "imagecap_unsupported_format_total",
    "Files rejected due to unsupported format.",
    ["extension", "mode"],
)

RETRIES_TOTAL = Counter(
    "imagecap_retries_total",
    "Inference retry attempts.",
    ["mode", "session_id"],
)

# ── Gauges ────────────────────────────────────────────────────────────────────

ACTIVE_REQUESTS = Gauge(
    "imagecap_active_requests",
    "Requests currently being processed.",
)

MODEL_LOAD_TIME = Gauge(
    "imagecap_model_load_duration_seconds",
    "Seconds taken to load the model into memory (one-shot).",
)

MEMORY_USAGE = Gauge(
    "imagecap_memory_usage_bytes",
    "Resident Set Size (RSS) of the Streamlit process in bytes.",
)

LAST_INFERENCE_TIME = Gauge(
    "imagecap_last_inference_latency_seconds",
    "Latency of the most recent inference call.",
    ["mode"],
)

BULK_QUEUE_SIZE = Gauge(
    "imagecap_bulk_queue_size",
    "Images still waiting in the current bulk job.",
)

MODEL_LOADED = Gauge(
    "imagecap_model_loaded",
    "1 if the model is currently loaded in memory, 0 otherwise.",
)

UPTIME_SECONDS = Gauge(
    "imagecap_uptime_seconds",
    "Seconds since the application process started.",
)

LAST_ERROR_TIMESTAMP = Gauge(
    "imagecap_last_error_timestamp",
    "Unix timestamp of the most recent error.",
    ["mode"],
)

# ── Histograms ────────────────────────────────────────────────────────────────

INFERENCE_LATENCY = Histogram(
    "imagecap_inference_latency_seconds",
    "Per-image inference latency in seconds.",
    ["mode", "client_ip", "session_id"],
    buckets=[0.1, 0.25, 0.5, 1.0, 2.0, 4.0, 8.0, 16.0, 32.0],
)

IMAGE_SIZE_BYTES = Histogram(
    "imagecap_image_size_bytes",
    "Size of each uploaded image in bytes.",
    ["mode"],
    buckets=[1_024, 10_240, 102_400, 512_000, 1_048_576, 5_242_880],
)

CAPTION_GENERATION_TIME = Histogram(
    "imagecap_caption_generation_seconds",
    "Time spent purely on caption text generation (model forward pass).",
    ["mode"],
    buckets=[0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 4.0, 8.0, 16.0],
)

BULK_IMAGES_PER_ZIP = Histogram(
    "imagecap_bulk_images_per_zip",
    "Number of images found inside each submitted ZIP file.",
    buckets=[1, 2, 5, 10, 20, 50, 100, 200],
)

# ── Summaries ─────────────────────────────────────────────────────────────────

CAPTION_LENGTH = Summary(
    "imagecap_caption_length_chars",
    "Character length of generated captions.",
    ["mode"],
)

BULK_BATCH_DURATION = Summary(
    "imagecap_bulk_batch_processing_seconds",
    "Wall-clock time to process an entire bulk ZIP batch.",
    ["client_ip", "session_id"],
)

IMAGE_WIDTH = Summary(
    "imagecap_image_width_pixels",
    "Width in pixels of processed images.",
    ["mode"],
)

IMAGE_HEIGHT = Summary(
    "imagecap_image_height_pixels",
    "Height in pixels of processed images.",
    ["mode"],
)

# ── Background pollers ────────────────────────────────────────────────────────

def _poll_system(interval: float = 5.0) -> None:
    proc = psutil.Process(os.getpid())
    while True:
        try:
            MEMORY_USAGE.set(proc.memory_info().rss)
            UPTIME_SECONDS.set(time.time() - _START_TIME)
        except Exception:
            pass
        time.sleep(interval)


def start_metrics_server(port: int) -> None:
    """Expose /metrics on *port* and start background pollers."""
    try:
        start_http_server(port)
        print(f"[metrics] Prometheus /metrics live on port {port}")
    except OSError:
        print(f"[metrics] Port {port} already in use — skipping server start")

    threading.Thread(target=_poll_system, daemon=True).start()