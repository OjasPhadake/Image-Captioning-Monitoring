"""
Wrappers around the raw Prometheus metrics.

Usage
─────
    from metrics.middleware import track_inference, track_bulk_batch

    with track_inference(mode="single", client_ip=ip, session_id=sid,
                         image_bytes=n, image_w=w, image_h=h) as token:
        caption = model.caption(image)
        token.set_caption(caption)

    with track_bulk_batch(client_ip=ip, session_id=sid):
        for img in images:
            with track_inference(mode="bulk", ...):
                ...
"""

import time
from contextlib import contextmanager

from metrics.metrics import (
    ACTIVE_REQUESTS,
    ERRORS_TOTAL, LAST_ERROR_TIMESTAMP,
    IMAGES_PROCESSED, CAPTIONS_GENERATED,
    IMAGE_SIZE_BYTES, IMAGE_WIDTH, IMAGE_HEIGHT,
    INFERENCE_LATENCY, CAPTION_GENERATION_TIME,
    BULK_BATCH_DURATION, BULK_QUEUE_SIZE,
    CAPTION_LENGTH,
    LAST_INFERENCE_TIME,
    REQUESTS_TOTAL,
    BYTES_PROCESSED,
    RETRIES_TOTAL,
)


@contextmanager
def track_inference(
    mode: str,
    client_ip: str = "unknown",
    session_id: str = "unknown",
    image_bytes: int = 0,
    image_w: int = 0,
    image_h: int = 0,
):
    """
    Context manager wrapping a single-image inference call.

    Yields a token with:
      token.set_caption(text)   — call after inference to record caption metrics
      token.set_gen_time(secs)  — optionally record pure generation time
    """

    class _Token:
        def set_caption(self, text: str):
            CAPTION_LENGTH.labels(mode=mode).observe(len(text))
            CAPTIONS_GENERATED.labels(mode=mode, session_id=session_id).inc()

        def set_gen_time(self, secs: float):
            CAPTION_GENERATION_TIME.labels(mode=mode).observe(secs)

    token = _Token()

    REQUESTS_TOTAL.labels(mode=mode, client_ip=client_ip, session_id=session_id).inc()

    if image_bytes > 0:
        IMAGE_SIZE_BYTES.labels(mode=mode).observe(image_bytes)
        BYTES_PROCESSED.labels(mode=mode).inc(image_bytes)

    if image_w > 0:
        IMAGE_WIDTH.labels(mode=mode).observe(image_w)
    if image_h > 0:
        IMAGE_HEIGHT.labels(mode=mode).observe(image_h)

    ACTIVE_REQUESTS.inc()
    t0 = time.perf_counter()
    try:
        yield token
        elapsed = time.perf_counter() - t0
        INFERENCE_LATENCY.labels(
            mode=mode, client_ip=client_ip, session_id=session_id
        ).observe(elapsed)
        LAST_INFERENCE_TIME.labels(mode=mode).set(elapsed)
        IMAGES_PROCESSED.labels(
            mode=mode, client_ip=client_ip, session_id=session_id
        ).inc()
    except Exception as exc:
        elapsed = time.perf_counter() - t0
        INFERENCE_LATENCY.labels(
            mode=mode, client_ip=client_ip, session_id=session_id
        ).observe(elapsed)
        ERRORS_TOTAL.labels(
            mode=mode,
            error_type=type(exc).__name__,
            client_ip=client_ip,
            session_id=session_id,
        ).inc()
        LAST_ERROR_TIMESTAMP.labels(mode=mode).set(time.time())
        raise
    finally:
        ACTIVE_REQUESTS.dec()


@contextmanager
def track_bulk_batch(
    client_ip: str = "unknown",
    session_id: str = "unknown",
):
    """Context manager wrapping an entire bulk ZIP batch."""
    t0 = time.perf_counter()
    try:
        yield
    finally:
        BULK_BATCH_DURATION.labels(
            client_ip=client_ip, session_id=session_id
        ).observe(time.perf_counter() - t0)
        BULK_QUEUE_SIZE.set(0)