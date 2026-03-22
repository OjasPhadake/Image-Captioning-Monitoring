"""
Utility helpers for the ImageCap Streamlit app.

  - extract_images_from_zip  : unpack a ZIP and return valid PIL Images
  - is_supported_image       : quick format check
  - get_client_ip            : best-effort remote IP extraction
  - get_session_id           : stable Streamlit session identifier
"""

from __future__ import annotations

import io
import os
import uuid
import zipfile
from pathlib import Path
from typing import Generator

import streamlit as st
from PIL import Image, UnidentifiedImageError

SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".tiff"}


# ── Image helpers ──────────────────────────────────────────────────────────────

def is_supported_image(filename: str) -> bool:
    return Path(filename).suffix.lower() in SUPPORTED_EXTENSIONS


def load_pil_from_bytes(data: bytes, filename: str = "") -> Image.Image:
    """Convert raw bytes → PIL Image, raising ValueError for bad data."""
    try:
        img = Image.open(io.BytesIO(data))
        img.load()          # force decode so corrupt files fail here
        return img
    except (UnidentifiedImageError, Exception) as exc:
        raise ValueError(f"Cannot decode image '{filename}': {exc}") from exc


# ── ZIP helpers ────────────────────────────────────────────────────────────────

def extract_images_from_zip(
    zip_bytes: bytes,
    max_size_mb: int = 50,
) -> Generator[tuple[str, Image.Image, int], None, None]:
    """
    Yield (filename, PIL.Image, file_size_bytes) for every supported image
    inside the ZIP.  Skips unsupported files and logs a warning.

    Parameters
    ----------
    zip_bytes   : raw bytes of the uploaded ZIP file
    max_size_mb : reject ZIPs larger than this (uncompressed)
    """
    max_bytes = max_size_mb * 1024 * 1024

    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        # Bomb check: total uncompressed size
        total = sum(i.file_size for i in zf.infolist())
        if total > max_bytes:
            raise ValueError(
                f"ZIP uncompressed content is {total / 1e6:.1f} MB, "
                f"exceeding the {max_size_mb} MB limit."
            )

        for info in zf.infolist():
            if info.is_dir():
                continue
            fname = Path(info.filename).name          # strip directory prefix
            if not is_supported_image(fname):
                st.warning(f"Skipped unsupported file: {info.filename}")
                continue
            try:
                raw = zf.read(info.filename)
                img = load_pil_from_bytes(raw, fname)
                yield fname, img, len(raw)
            except ValueError as exc:
                st.warning(str(exc))


# ── Session / client helpers ───────────────────────────────────────────────────

def get_session_id() -> str:
    """
    Return a stable UUID for the current Streamlit session.
    Stored in st.session_state so it survives re-runs.
    """
    if "session_id" not in st.session_state:
        st.session_state["session_id"] = str(uuid.uuid4())[:8]
    return st.session_state["session_id"]


def get_client_ip() -> str:
    """
    Best-effort extraction of the client's remote IP.
    Streamlit doesn't expose this natively; we try the runtime headers.
    Falls back to 'unknown' gracefully.
    """
    try:
        from streamlit.web.server.websocket_headers import _get_websocket_headers  # type: ignore
        headers = _get_websocket_headers()
        if headers:
            return (
                headers.get("X-Forwarded-For")
                or headers.get("X-Real-Ip")
                or "unknown"
            )
    except Exception:
        pass
    return "unknown"