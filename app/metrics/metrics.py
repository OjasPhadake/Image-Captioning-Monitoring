"""
All Prometheus metric definitions for the ImageCap application.

Metric inventory
────────────────
Counters
  images_processed_total          – total images captioned, labelled by mode
  errors_total                    – total errors, labelled by mode + error_type

Gauges
  active_requests                 – requests currently in flight
  model_load_duration_seconds     – how long the model took to load (one-shot)
  memory_usage_bytes              – RSS memory of this process

Histograms
  inference_latency_seconds       – per-image inference time, labelled by mode
  image_size_bytes                – size of each uploaded image

Summary
  caption_length_chars            – length of the generated caption text
  bulk_batch_processing_seconds   – wall-clock time for a full bulk batch

Custom labels used across metrics
  mode        – "single" | "bulk"
  error_type  – e.g. "inference_error", "zip_error", "unsupported_format"
  client_ip   – remote IP of the request (set at call-site)
  session_id  – Streamlit session ID (set at call-site)
"""

from prometheus_client import (
    Counter,
    Gauge,
    Histogram,
    Summary,
    start_http_server,
    REGISTRY,
)

import os, psutil, threading, time

# ── Counters ──────────────────────────────────────────────────────────────────
IMAGES_PROCESSED = Counter(
    "imagecap_images_processed_total",
    "Total number of images successfully captioned.",
    ["mode", "client_ip", "session_id"],          # mode = single | bulk
)

ERRORS_TOTAL = Counter(
    "imagecap_errors_total",
    "Total errors encountered during processing.",
    ["mode", "error_type", "client_ip", "session_id"],
)

REQUESTS_TOTAL = Counter(
    "imagecap_requests_total",
    "Total HTTP-equivalent requests received by the app.",
    ["mode", "client_ip", "session_id"],
)

# ── Gauges ────────────────────────────────────────────────────────────────────
ACTIVE_REQUESTS = Gauge(
    "imagecap_active_requests",
    "Number of caption requests currently being processed.",
)

MODEL_LOAD_TIME = Gauge(
    "imagecap_model_load_duration_seconds",
    "Wall-clock seconds taken to load the model into memory (one-shot).",
)

MEMORY_USAGE = Gauge(
    "imagecap_memory_usage_bytes",
    "Resident Set Size (RSS) memory of the Streamlit process in bytes.",
)

LAST_INFERENCE_TIME = Gauge(
    "imagecap_last_inference_latency_seconds",
    "Latency of the most recent inference call in seconds.",
    ["mode"],
)

BULK_QUEUE_SIZE = Gauge(
    "imagecap_bulk_queue_size",
    "Number of images still waiting to be processed in the current bulk job.",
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
    buckets=[1_024, 10_240, 102_400, 512_000, 1_048_576, 5_242_880, 10_485_760],
)

# ── Summaries ─────────────────────────────────────────────────────────────────
CAPTION_LENGTH = Summary(
    "imagecap_caption_length_chars",
    "Character length of captions produced by the model.",
    ["mode"],
)

BULK_BATCH_DURATION = Summary(
    "imagecap_bulk_batch_processing_seconds",
    "Wall-clock time (seconds) to process an entire bulk ZIP batch.",
    ["client_ip", "session_id"],
)

# ── Background memory poller ──────────────────────────────────────────────────
def _poll_memory(interval: float = 5.0) -> None:
    """Updates MEMORY_USAGE every *interval* seconds in a daemon thread."""
    proc = psutil.Process(os.getpid())
    while True:
        try:
            MEMORY_USAGE.set(proc.memory_info().rss)
        except Exception:
            pass
        time.sleep(interval)


def start_metrics_server(port: int) -> None:
    """
    Expose /metrics on *port* and launch the background memory poller.
    Safe to call multiple times – only the first call starts the server.
    """
    try:
        start_http_server(port)
        print(f"[metrics] Prometheus /metrics endpoint live on port {port}")
    except OSError:
        # Already started (e.g. Streamlit hot-reload)
        print(f"[metrics] /metrics server already running on port {port}, skipping.")

    t = threading.Thread(target=_poll_memory, daemon=True)
    t.start()