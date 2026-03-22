"""
Convenience wrappers around the raw Prometheus metrics.

Usage
─────
    from metrics.middleware import track_inference, track_bulk_batch

    # single image
    with track_inference(mode="single", client_ip=ip, session_id=sid):
        caption = model.caption(image)

    # bulk batch
    with track_bulk_batch(client_ip=ip, session_id=sid):
        captions = [model.caption(img) for img in images]
"""

import time
from contextlib import contextmanager

from metrics.metrics import (
    ACTIVE_REQUESTS,
    ERRORS_TOTAL,
    IMAGES_PROCESSED,
    IMAGE_SIZE_BYTES,
    INFERENCE_LATENCY,
    BULK_BATCH_DURATION,
    CAPTION_LENGTH,
    LAST_INFERENCE_TIME,
    REQUESTS_TOTAL,
    BULK_QUEUE_SIZE,
)


@contextmanager
def track_inference(
    mode: str,
    client_ip: str = "unknown",
    session_id: str = "unknown",
    image_bytes: int = 0,
):
    """
    Context manager that wraps a single-image inference call.
    Tracks: active requests, latency histogram, counter, image size,
            caption length (caller must call .set_caption() on the token).
    Yields a token with a `set_caption(text)` method so callers can record
    caption length after inference.
    """

    class _Token:
        def set_caption(self, text: str):
            CAPTION_LENGTH.labels(mode=mode).observe(len(text))

    token = _Token()

    REQUESTS_TOTAL.labels(
        mode=mode, client_ip=client_ip, session_id=session_id
    ).inc()

    if image_bytes > 0:
        IMAGE_SIZE_BYTES.labels(mode=mode).observe(image_bytes)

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
        error_type = type(exc).__name__
        ERRORS_TOTAL.labels(
            mode=mode,
            error_type=error_type,
            client_ip=client_ip,
            session_id=session_id,
        ).inc()
        raise
    finally:
        ACTIVE_REQUESTS.dec()


@contextmanager
def track_bulk_batch(
    client_ip: str = "unknown",
    session_id: str = "unknown",
):
    """
    Context manager that wraps an entire bulk ZIP batch.
    Tracks: total batch wall-clock time via Summary.
    """
    t0 = time.perf_counter()
    try:
        yield
    finally:
        elapsed = time.perf_counter() - t0
        BULK_BATCH_DURATION.labels(
            client_ip=client_ip, session_id=session_id
        ).observe(elapsed)
        BULK_QUEUE_SIZE.set(0)  # reset after batch completes