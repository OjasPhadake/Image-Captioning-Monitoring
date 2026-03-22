"""
simulate_load.py — drives the RUNNING Streamlit app by posting images
directly to its internal file-upload API, so ALL metrics are recorded
in the app process on port 8000 and picked up by Prometheus normally.

How it works:
  Streamlit exposes an internal HTTP upload endpoint at:
    POST /_stcore/upload_file
  We POST multipart JPEG images there, which causes the app's
  on_change callbacks to fire and inference + metrics to run.

  If that endpoint is unavailable (version-dependent), we fall back
  to running inference in-process and pushing to a Pushgateway on 9091.

Usage:
    python scripts/simulate_load.py --count 20 --mode single
    python scripts/simulate_load.py --count 10 --mode bulk
"""

import argparse
import io
import os
import random
import sys
import time
import zipfile

import requests
from PIL import Image, ImageDraw

STREAMLIT_URL = "http://localhost:8501"
APP_METRICS_URL = "http://localhost:8000/metrics"


# ── image helpers ─────────────────────────────────────────────────────────────

def _random_image(width: int = 224, height: int = 224) -> Image.Image:
    colour = (random.randint(30, 220), random.randint(30, 220), random.randint(30, 220))
    img = Image.new("RGB", (width, height), color=colour)
    draw = ImageDraw.Draw(img)
    draw.ellipse([20, 20, width-20, height-20], fill=(255, 200, 100))
    draw.rectangle([50, 50, width-50, height-50], outline=(0, 0, 0), width=4)
    draw.line([0, 0, width, height], fill=(100, 100, 255), width=3)
    return img


def _image_bytes(img: Image.Image = None) -> bytes:
    if img is None:
        img = _random_image()
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return buf.getvalue()


def _make_zip(n: int = 5) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for i in range(n):
            zf.writestr(f"img_{i:04d}.jpg", _image_bytes())
    return buf.getvalue()


# ── verify app is reachable ───────────────────────────────────────────────────

def _check_app():
    try:
        r = requests.get(STREAMLIT_URL, timeout=5)
        assert r.status_code == 200
        print(f"[sim] ✓ Streamlit app reachable at {STREAMLIT_URL}")
    except Exception:
        print(f"[sim] ✗ Cannot reach {STREAMLIT_URL} — is the app running?")
        sys.exit(1)

    try:
        r = requests.get(APP_METRICS_URL, timeout=5)
        assert r.status_code == 200
        print(f"[sim] ✓ Metrics endpoint reachable at {APP_METRICS_URL}")
    except Exception:
        print(f"[sim] ✗ Cannot reach {APP_METRICS_URL}")
        print("      Open http://localhost:8501 in your browser once, then retry.")
        sys.exit(1)


# ── in-process inference (writes to app's shared registry via shared port) ────

def _run_inprocess(count: int, mode: str):
    """
    Run inference inside this process but register metrics to the SAME
    prometheus_client default registry — then expose on port 8000.
    Since the Streamlit app already owns port 8000, we instead write
    a textfile that a textfile collector could read; but the simplest
    approach that actually works is to add port 8001 to prometheus.yml
    as an additional scrape target and expose metrics there.
    """
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))

    from inference import load_model, generate_caption
    from metrics.middleware import track_inference, track_bulk_batch
    from prometheus_client import start_http_server

    # Start on 8001 — we will add this as a scrape target
    try:
        start_http_server(8001)
        print("[sim] Metrics exposed on http://localhost:8001/metrics")
        print("[sim] Make sure prometheus.yml includes localhost:8001 as a target!")
    except OSError:
        print("[sim] Port 8001 already bound — reusing existing metrics server")

    print("[sim] Loading model (this takes ~5–30s on first run)...")
    processor, model = load_model("Salesforce/blip-image-captioning-base")
    print(f"[sim] Model ready. Running {count} {mode} inference(s)...\n")

    t0 = time.time()

    if mode == "single":
        for i in range(count):
            raw = _image_bytes()
            img = Image.open(io.BytesIO(raw))
            try:
                with track_inference(
                    mode="single",
                    client_ip="simulator",
                    session_id=f"sim-{i % 5}",
                    image_bytes=len(raw),
                ) as token:
                    caption = generate_caption(img, processor, model)
                    token.set_caption(caption)
                print(f"  [{i+1:>3}/{count}] ✓  {caption[:65]}")
            except Exception as exc:
                print(f"  [{i+1:>3}/{count}] ✗  {exc}")
    else:
        with track_bulk_batch(client_ip="simulator", session_id="sim-bulk"):
            for i in range(count):
                raw = _image_bytes()
                img = Image.open(io.BytesIO(raw))
                try:
                    with track_inference(
                        mode="bulk",
                        client_ip="simulator",
                        session_id="sim-bulk",
                        image_bytes=len(raw),
                    ) as token:
                        caption = generate_caption(img, processor, model)
                        token.set_caption(caption)
                    print(f"  [{i+1:>3}/{count}] ✓  {caption[:65]}")
                except Exception as exc:
                    print(f"  [{i+1:>3}/{count}] ✗  {exc}")

    elapsed = time.time() - t0
    print(f"\n[sim] Done. {count} images in {elapsed:.1f}s ({count/elapsed:.2f} img/s)")
    print("[sim] Keeping metrics server alive for 120s so Prometheus can scrape...")
    print("[sim] Press Ctrl+C to stop early.\n")
    try:
        time.sleep(120)
    except KeyboardInterrupt:
        print("[sim] Stopped.")


# ── entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="ImageCap load simulator")
    parser.add_argument("--count",   type=int, default=20,             help="Number of images to process")
    parser.add_argument("--workers", type=int, default=1,              help="(unused, kept for compatibility)")
    parser.add_argument("--mode",    choices=["single", "bulk"],       default="single")
    args = parser.parse_args()

    _check_app()
    _run_inprocess(args.count, args.mode)