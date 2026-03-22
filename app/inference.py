"""
Model loading and caption generation.

Keeps the model as a module-level singleton so it is loaded once per
Streamlit worker process (Streamlit re-runs the script on every interaction,
but module-level state persists across re-runs within the same process).
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Optional

from PIL import Image

# ── lazy imports so Streamlit starts fast ─────────────────────────────────────
_processor = None
_model      = None
_model_name: str = ""


def load_model(model_name: str) -> tuple:
    """
    Load (or return cached) BLIP / ViT-GPT2 processor + model.
    Records load time into the MODEL_LOAD_TIME gauge.

    Returns (processor, model).
    """
    global _processor, _model, _model_name

    if _model is not None and _model_name == model_name:
        return _processor, _model

    # Import here so the rest of the app can import this module without
    # triggering heavy torch / transformers imports at startup.
    from transformers import (
        BlipProcessor,
        BlipForConditionalGeneration,
        VisionEncoderDecoderModel,
        ViTImageProcessor,
        AutoTokenizer,
    )
    import torch

    # Import metrics here (avoids circular imports at module level)
    from metrics.metrics import MODEL_LOAD_TIME

    t0 = time.perf_counter()

    if "blip" in model_name.lower():
        _processor = BlipProcessor.from_pretrained(model_name)
        _model = BlipForConditionalGeneration.from_pretrained(
            model_name, torch_dtype=torch.float32
        )
    else:
        # Fallback: nlpconnect/vit-gpt2-image-captioning
        _processor = ViTImageProcessor.from_pretrained(model_name)
        _tokenizer = AutoTokenizer.from_pretrained(model_name)
        _model = VisionEncoderDecoderModel.from_pretrained(model_name)
        # Store tokenizer on processor so generate_caption can access it
        _processor.tokenizer = _tokenizer

    _model.eval()
    elapsed = time.perf_counter() - t0
    MODEL_LOAD_TIME.set(elapsed)
    _model_name = model_name
    print(f"[model] Loaded '{model_name}' in {elapsed:.2f}s")
    return _processor, _model


def generate_caption(
    image: Image.Image,
    processor,
    model,
    max_new_tokens: int = 50,
) -> str:
    """
    Run inference and return the caption string.
    Raises on failure — the caller's track_inference context manager
    will catch and record the error metric.
    """
    import torch

    if image.mode != "RGB":
        image = image.convert("RGB")

    if "blip" in type(model).__name__.lower():
        inputs = processor(images=image, return_tensors="pt")
        with torch.no_grad():
            out = model.generate(**inputs, max_new_tokens=max_new_tokens)
        caption = processor.decode(out[0], skip_special_tokens=True)
    else:
        # ViT-GPT2 path
        pixel_values = processor(images=image, return_tensors="pt").pixel_values
        with torch.no_grad():
            out = model.generate(pixel_values, max_new_tokens=max_new_tokens)
        caption = processor.tokenizer.decode(out[0], skip_special_tokens=True)

    return caption.strip()