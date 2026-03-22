"""
model/load_model.py
───────────────────
Standalone model loader used for pre-downloading the model weights
before the app starts (e.g. in Docker builds or CI pipelines).

This file is NOT imported by the app at runtime — the app uses
app/inference.py directly. This script is a utility helper.

Usage:
    # Pre-download and verify the model
    python model/load_model.py

    # Use a different model
    MODEL_NAME=nlpconnect/vit-gpt2-image-captioning python model/load_model.py
"""

import os
import sys
import time

# allow running from project root
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))

MODEL_NAME = os.getenv("MODEL_NAME", "Salesforce/blip-image-captioning-base")


def download_and_verify(model_name: str) -> None:
    """
    Download model weights from HuggingFace Hub and run a single
    test inference to confirm the model is working correctly.
    """
    print(f"Loading model: {model_name}")
    print("(First run downloads ~1 GB from HuggingFace Hub — subsequent runs use cache)")
    print()

    t0 = time.time()

    from transformers import BlipProcessor, BlipForConditionalGeneration
    import torch
    from PIL import Image

    processor = BlipProcessor.from_pretrained(model_name)
    model = BlipForConditionalGeneration.from_pretrained(
        model_name, torch_dtype=torch.float32
    )
    model.eval()

    load_time = time.time() - t0
    print(f"Model loaded in {load_time:.1f}s")

    # Verify with a dummy image
    print("Running test inference on a 224x224 grey image...")
    dummy = Image.new("RGB", (224, 224), color=(200, 200, 200))
    inputs = processor(images=dummy, return_tensors="pt")

    t1 = time.time()
    with torch.no_grad():
        out = model.generate(**inputs, max_new_tokens=20)
    caption = processor.decode(out[0], skip_special_tokens=True)
    infer_time = time.time() - t1

    print(f"Test caption   : '{caption}'")
    print(f"Inference time : {infer_time:.2f}s")
    print()

    cache_dir = os.path.expanduser("~/.cache/huggingface/hub")
    if os.path.exists(cache_dir):
        total = sum(
            os.path.getsize(os.path.join(dp, f))
            for dp, _, files in os.walk(cache_dir)
            for f in files
        )
        print(f"Model cache    : {cache_dir} ({total / 1e9:.2f} GB)")

    print()
    print("Model is ready. You can now run the app with:")
    print("  ./scripts/run_app.sh")


if __name__ == "__main__":
    download_and_verify(MODEL_NAME)