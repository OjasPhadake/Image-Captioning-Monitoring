"""
simulate_load.py - generate synthetic traffic to the ImageCap app so
you can trigger and verify Prometheus alerts before the demo.

Usage:
    # Install dependency
    pip install requests Pillow

    # Run (defaults to 20 requests, 2 workers)
    python scripts/simulate_load.py

    # Custom
    python scripts/simulate_load.py --url http://localhost:8501 --count 50 --workers 4 --mode bulk
"""

import argparse
import io
import random
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests
from PIL import Image, ImageDraw

# Helpers to generate random images and ZIPs in-memory, without hitting the filesystem.

def _random_image_bytes(width: int = 224, height: int = 224) -> bytes:
    """Generate a random coloured PIL image and return it as JPEG bytes."""
    colour = (random.randint(0, 255), random.randint(0, 255), random.randint(0, 255))
    img = Image.new("RGB", (width, height), color=colour)
    draw = ImageDraw.Draw(img)
    # draw a couple of shapes so the model has *something* to look at
    draw.ellipse([40, 40, 180, 180], fill=(255, 255, 255, 128))
    draw.rectangle([60, 60, 160, 160], outline="black", width=3)
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


def _make_zip(n_images: int = 5) -> bytes:
    """Bundle *n_images* random images into an in-memory ZIP."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for i in range(n_images):
            zf.writestr(f"image_{i:04d}.jpg", _random_image_bytes())
    return buf.getvalue()


# ── Direct Prometheus metrics bump (bypasses Streamlit UI) ────────────────────
# The Streamlit app exposes metrics at :8000/metrics but we can't POST to it.
# Instead we call the app's internal Python objects via the metrics HTTP endpoint
# by directly hitting the prometheus pushgateway-style approach — but since we
# don't have a pushgateway, we just drive the Streamlit UI via HTTP upload.
#
# For load-test purposes, we hit the metrics port to verify it is alive, then
# we create artificial counter increments by uploading images via the Streamlit
# file-upload endpoint (multipart POST to the internal component endpoint).
#
# NOTE: Streamlit's internal API is not public; the most reliable approach is to
# drive the app with a headless browser (Playwright/Selenium). For this script
# we use the simpler approach: directly import and call the inference function,
# recording metrics ourselves — ideal for running in the same venv.

def simulate_via_inference(count: int, mode: str, workers: int) -> None:
    """Call generate_caption() directly and record metrics — no HTTP needed."""
    import sys, os
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))

    from inference import load_model, generate_caption
    from metrics.metrics import start_metrics_server
    from metrics.middleware import track_inference, track_bulk_batch
    import config

    # Start metrics server (no-op if already running)
    start_metrics_server(config.METRICS_PORT)

    processor, model = load_model(config.MODEL_NAME)

    def _run_single(idx: int):
        img_bytes = _random_image_bytes()
        image = Image.open(io.BytesIO(img_bytes))
        try:
            with track_inference(
                mode=mode,
                client_ip="simulate_load.py",
                session_id=f"sim-{idx % 5}",
                image_bytes=len(img_bytes),
            ) as token:
                caption = generate_caption(image, processor, model)
                token.set_caption(caption)
            print(f"[{idx+1}/{count}] {mode} ✓  caption: {caption[:60]}")
        except Exception as exc:
            print(f"[{idx+1}/{count}] {mode} ✗  {exc}")

    print(f"\nSimulating {count} {mode} requests with {workers} worker(s)...\n")
    t0 = time.time()

    if workers == 1:
        for i in range(count):
            _run_single(i)
    else:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = [pool.submit(_run_single, i) for i in range(count)]
            for f in as_completed(futs):
                f.result()  # re-raise any exception

    elapsed = time.time() - t0
    print(f"\nDone. {count} images in {elapsed:.1f}s  ({count/elapsed:.2f} img/s)")
    print(f"Check metrics at http://localhost:{8000}/metrics")


# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="ImageCap load simulator")
    parser.add_argument("--count",   type=int, default=20,     help="Number of images to process")
    parser.add_argument("--workers", type=int, default=1,      help="Parallel workers")
    parser.add_argument("--mode",    choices=["single","bulk"], default="single")
    args = parser.parse_args()

    simulate_via_inference(args.count, args.mode, args.workers)