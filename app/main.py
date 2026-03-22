# """
# ImageCap – AI Image Captioning
# Streamlit entry point.

# Run:
#     streamlit run app/main.py --server.port 8501
# """

# from __future__ import annotations

# import io
# import sys
# import os

# # ── Ensure app/ is ALWAYS the first entry on sys.path ────────────────────────
# # Streamlit may change cwd, so we resolve the absolute path of this file's
# # directory and insert it at position 0, evicting any conflicting 'metrics'
# # package (e.g. from prometheus_client internals) that might shadow our local one.
# # _APP_DIR = os.path.dirname(os.path.abspath(__file__))
# # if _APP_DIR not in sys.path:
# #     sys.path.insert(0, _APP_DIR)
# # # Also remove any other 'metrics' entries that shadowed ours
# # sys.path = [_APP_DIR] + [p for p in sys.path if p != _APP_DIR]

# import config
# from inference import load_model, generate_caption
# from utils import (
#     extract_images_from_zip,
#     get_client_ip,
#     get_session_id,
# )
# from metrics import (
#     start_metrics_server,
#     track_inference,
#     track_bulk_batch
# )
# from metrics.metrics import BULK_QUEUE_SIZE

# import streamlit as st
# from PIL import Image

# import config
# from inference import load_model, generate_caption
# from utils import (
#     extract_images_from_zip,
#     get_client_ip,
#     get_session_id,
# )
# from metrics import start_metrics_server, track_inference, track_bulk_batch
# from metrics.metrics import BULK_QUEUE_SIZE

# # ── One-time setup (runs once per worker process) ─────────────────────────────
# if "metrics_started" not in st.session_state:
#     start_metrics_server(config.METRICS_PORT)
#     st.session_state["metrics_started"] = True

# # ── Page config ───────────────────────────────────────────────────────────────
# st.set_page_config(
#     page_title=config.APP_TITLE,
#     page_icon="🖼️",
#     layout="wide",
#     initial_sidebar_state="expanded",
# )

# # ── Custom CSS ────────────────────────────────────────────────────────────────
# st.markdown(
#     """
#     <style>
#         @import url('https://fonts.googleapis.com/css2?family=DM+Serif+Display&family=DM+Sans:wght@400;500;600&display=swap');

#         html, body, [class*="css"] { font-family: 'DM Sans', sans-serif; }
#         h1, h2, h3 { font-family: 'DM Serif Display', serif; }

#         .caption-box {
#             background: #f0f4ff;
#             border-left: 4px solid #4361ee;
#             border-radius: 6px;
#             padding: 12px 16px;
#             margin-top: 8px;
#             font-size: 1.05rem;
#             color: #1a1a2e;
#         }
#         .metric-pill {
#             display: inline-block;
#             background: #e8f4fd;
#             color: #1565c0;
#             border-radius: 20px;
#             padding: 2px 12px;
#             font-size: 0.82rem;
#             font-weight: 600;
#             margin: 2px;
#         }
#         .stButton > button {
#             background-color: #4361ee;
#             color: white;
#             border-radius: 8px;
#             font-weight: 600;
#             border: none;
#             padding: 0.5rem 1.5rem;
#         }
#         .stButton > button:hover { background-color: #3a0ca3; }
#     </style>
#     """,
#     unsafe_allow_html=True,
# )

# # ── Sidebar ───────────────────────────────────────────────────────────────────
# with st.sidebar:
#     st.title("⚙️ Settings")
#     st.markdown("---")
#     st.markdown(f"**Model:** `{config.MODEL_NAME}`")
#     st.markdown(f"**Session ID:** `{get_session_id()}`")
#     st.markdown(f"**Metrics port:** `{config.METRICS_PORT}`")
#     st.markdown(
#         f"[Open /metrics](http://localhost:{config.METRICS_PORT}/metrics)",
#         unsafe_allow_html=False,
#     )
#     st.markdown("---")
#     max_tokens = st.slider("Max caption tokens", 20, 100, 50, step=5)
#     st.markdown("---")
#     st.caption(f"v{config.APP_VERSION}")

# # ── Load model (cached across re-runs) ────────────────────────────────────────
# @st.cache_resource(show_spinner="Loading model… (first run only)")
# def get_model():
#     return load_model(config.MODEL_NAME)

# processor, model = get_model()

# # ── Main header ───────────────────────────────────────────────────────────────
# st.title("🖼️ ImageCap")
# st.markdown(
#     "Generate natural-language captions for images using a CPU-friendly AI model. "
#     "Switch between **Single** and **Bulk** mode using the tabs below."
# )

# client_ip  = get_client_ip()
# session_id = get_session_id()

# # ── Tabs ──────────────────────────────────────────────────────────────────────
# tab_single, tab_bulk = st.tabs(["🔍 Single Image", "📦 Bulk (ZIP)"])

# # ════════════════════════════════════════════════════════════════════════════ #
# #  SINGLE MODE                                                                 #
# # ════════════════════════════════════════════════════════════════════════════ #
# with tab_single:
#     st.subheader("Upload a single image")
#     uploaded_file = st.file_uploader(
#         "Choose an image", type=["jpg", "jpeg", "png", "webp", "bmp"]
#     )

#     if uploaded_file is not None:
#         raw_bytes = uploaded_file.read()
#         image     = Image.open(io.BytesIO(raw_bytes))

#         col_img, col_result = st.columns([1, 1])
#         with col_img:
#             st.image(image, caption=uploaded_file.name, use_container_width=True)

#         with col_result:
#             if st.button("✨ Generate Caption", key="btn_single"):
#                 with st.spinner("Running inference…"):
#                     try:
#                         with track_inference(
#                             mode="single",
#                             client_ip=client_ip,
#                             session_id=session_id,
#                             image_bytes=len(raw_bytes),
#                         ) as token:
#                             caption = generate_caption(
#                                 image, processor, model, max_new_tokens=max_tokens
#                             )
#                             token.set_caption(caption)

#                         st.markdown(
#                             f'<div class="caption-box">💬 {caption}</div>',
#                             unsafe_allow_html=True,
#                         )
#                         st.success("Caption generated!")
#                     except Exception as exc:
#                         st.error(f"Inference failed: {exc}")


# # ════════════════════════════════════════════════════════════════════════════ #
# #  BULK MODE                                                                   #
# # ════════════════════════════════════════════════════════════════════════════ #
# with tab_bulk:
#     st.subheader("Upload a ZIP of images")
#     st.info(
#         f"Max uncompressed ZIP size: **{config.MAX_ZIP_SIZE_MB} MB**.  "
#         "Unsupported file types inside the ZIP are skipped automatically."
#     )

#     zip_file = st.file_uploader("Choose a ZIP file", type=["zip"], key="bulk_uploader")

#     if zip_file is not None:
#         if st.button("🚀 Process All Images", key="btn_bulk"):
#             zip_bytes = zip_file.read()
#             results: list[dict] = []
#             errors:  list[str]  = []

#             try:
#                 image_list = list(
#                     extract_images_from_zip(zip_bytes, config.MAX_ZIP_SIZE_MB)
#                 )
#             except ValueError as exc:
#                 st.error(str(exc))
#                 st.stop()

#             if not image_list:
#                 st.warning("No supported images found in the ZIP.")
#                 st.stop()

#             progress = st.progress(0.0, text="Starting…")
#             BULK_QUEUE_SIZE.set(len(image_list))

#             with track_bulk_batch(client_ip=client_ip, session_id=session_id):
#                 for idx, (fname, img, img_bytes) in enumerate(image_list):
#                     progress.progress(
#                         (idx + 1) / len(image_list),
#                         text=f"Processing {fname} ({idx + 1}/{len(image_list)})",
#                     )
#                     BULK_QUEUE_SIZE.set(len(image_list) - idx - 1)

#                     try:
#                         with track_inference(
#                             mode="bulk",
#                             client_ip=client_ip,
#                             session_id=session_id,
#                             image_bytes=img_bytes,
#                         ) as token:
#                             caption = generate_caption(
#                                 img, processor, model, max_new_tokens=max_tokens
#                             )
#                             token.set_caption(caption)
#                         results.append({"File": fname, "Caption": caption})
#                     except Exception as exc:
#                         errors.append(f"{fname}: {exc}")
#                         results.append({"File": fname, "Caption": f"⚠️ Error: {exc}"})

#             progress.empty()
#             st.success(
#                 f"Done! Processed **{len(results)}** image(s). "
#                 f"Errors: **{len(errors)}**."
#             )

#             # Display results table
#             st.dataframe(results, use_container_width=True)

#             # Download CSV
#             import csv, io as _io
#             buf = _io.StringIO()
#             writer = csv.DictWriter(buf, fieldnames=["File", "Caption"])
#             writer.writeheader()
#             writer.writerows(results)
#             st.download_button(
#                 "⬇️ Download CSV",
#                 data=buf.getvalue(),
#                 file_name="captions.csv",
#                 mime="text/csv",
#             )

#             if errors:
#                 with st.expander("⚠️ Errors"):
#                     for e in errors:
#                         st.text(e)
"""
ImageCap – AI Image Captioning  ·  Streamlit entry point
Run:  streamlit run app/main.py --server.port 8501
"""

from __future__ import annotations
import io, sys, os

_APP_DIR = os.path.dirname(os.path.abspath(__file__))
if _APP_DIR not in sys.path:
    sys.path.insert(0, _APP_DIR)
sys.path = [_APP_DIR] + [p for p in sys.path if p != _APP_DIR]

import streamlit as st
from PIL import Image

import config
from inference import load_model, generate_caption
from utils import extract_images_from_zip, get_client_ip, get_session_id
from metrics import start_metrics_server, track_inference, track_bulk_batch
from metrics.metrics import (
    BULK_QUEUE_SIZE, ZIP_FILES_PROCESSED,
    BULK_IMAGES_PER_ZIP, MODEL_LOADED,
)

# ── One-time metrics server startup ──────────────────────────────────────────
if "metrics_started" not in st.session_state:
    start_metrics_server(config.METRICS_PORT)
    st.session_state["metrics_started"] = True

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title=config.APP_TITLE,
    page_icon="🖼️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Serif+Display&family=DM+Sans:wght@400;500;600&display=swap');
html, body, [class*="css"] { font-family: 'DM Sans', sans-serif; }
h1, h2, h3 { font-family: 'DM Serif Display', serif; }
.caption-box {
    background: #f0f4ff; border-left: 4px solid #4361ee;
    border-radius: 6px; padding: 12px 16px; margin-top: 8px;
    font-size: 1.05rem; color: #1a1a2e;
}
.stButton > button {
    background-color: #4361ee; color: white;
    border-radius: 8px; font-weight: 600; border: none; padding: 0.5rem 1.5rem;
}
.stButton > button:hover { background-color: #3a0ca3; }
</style>
""", unsafe_allow_html=True)

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.title("⚙️ Settings")
    st.markdown("---")
    st.markdown(f"**Model:** `{config.MODEL_NAME}`")
    st.markdown(f"**Session ID:** `{get_session_id()}`")
    st.markdown(f"**Metrics port:** `{config.METRICS_PORT}`")
    max_tokens = st.slider("Max caption tokens", 20, 100, 50, step=5)
    st.markdown("---")
    st.caption(f"v{config.APP_VERSION}")

# ── Model ─────────────────────────────────────────────────────────────────────
@st.cache_resource(show_spinner="Loading model… (first run only)")
def get_model():
    MODEL_LOADED.set(0)
    p, m = load_model(config.MODEL_NAME)
    MODEL_LOADED.set(1)
    return p, m

processor, model = get_model()

# ── Header ────────────────────────────────────────────────────────────────────
st.title("🖼️ ImageCap")
st.markdown(
    "Generate natural-language captions using a CPU-friendly AI model. "
    "Switch between **Single** and **Bulk** mode below."
)

client_ip  = get_client_ip()
session_id = get_session_id()

tab_single, tab_bulk = st.tabs(["🔍 Single Image", "📦 Bulk (ZIP)"])

# ── Single mode ───────────────────────────────────────────────────────────────
with tab_single:
    st.subheader("Upload a single image")
    uploaded_file = st.file_uploader(
        "Choose an image", type=["jpg", "jpeg", "png", "webp", "bmp"]
    )

    if uploaded_file is not None:
        raw_bytes = uploaded_file.read()
        image = Image.open(io.BytesIO(raw_bytes))
        w, h = image.size

        col_img, col_result = st.columns([1, 1])
        with col_img:
            st.image(image, caption=uploaded_file.name, use_container_width=True)

        with col_result:
            if st.button("✨ Generate Caption", key="btn_single"):
                with st.spinner("Running inference…"):
                    try:
                        with track_inference(
                            mode="single",
                            client_ip=client_ip,
                            session_id=session_id,
                            image_bytes=len(raw_bytes),
                            image_w=w,
                            image_h=h,
                        ) as token:
                            t_gen = __import__("time").perf_counter()
                            caption = generate_caption(image, processor, model, max_new_tokens=max_tokens)
                            token.set_gen_time(__import__("time").perf_counter() - t_gen)
                            token.set_caption(caption)

                        st.markdown(
                            f'<div class="caption-box">💬 {caption}</div>',
                            unsafe_allow_html=True,
                        )
                        st.success("Caption generated!")
                    except Exception as exc:
                        st.error(f"Inference failed: {exc}")

# ── Bulk mode ─────────────────────────────────────────────────────────────────
with tab_bulk:
    st.subheader("Upload a ZIP of images")
    st.info(f"Max uncompressed ZIP size: **{config.MAX_ZIP_SIZE_MB} MB**. Unsupported files are skipped.")

    zip_file = st.file_uploader("Choose a ZIP file", type=["zip"], key="bulk_uploader")

    if zip_file is not None:
        if st.button("🚀 Process All Images", key="btn_bulk"):
            zip_bytes = zip_file.read()
            results, errors = [], []

            try:
                image_list = list(extract_images_from_zip(zip_bytes, config.MAX_ZIP_SIZE_MB))
            except ValueError as exc:
                st.error(str(exc))
                st.stop()

            if not image_list:
                st.warning("No supported images found in the ZIP.")
                st.stop()

            ZIP_FILES_PROCESSED.labels(client_ip=client_ip, session_id=session_id).inc()
            BULK_IMAGES_PER_ZIP.observe(len(image_list))
            BULK_QUEUE_SIZE.set(len(image_list))

            progress = st.progress(0.0, text="Starting…")

            with track_bulk_batch(client_ip=client_ip, session_id=session_id):
                for idx, (fname, img, img_bytes) in enumerate(image_list):
                    w, h = img.size
                    progress.progress(
                        (idx + 1) / len(image_list),
                        text=f"Processing {fname} ({idx+1}/{len(image_list)})",
                    )
                    BULK_QUEUE_SIZE.set(len(image_list) - idx - 1)

                    try:
                        with track_inference(
                            mode="bulk",
                            client_ip=client_ip,
                            session_id=session_id,
                            image_bytes=img_bytes,
                            image_w=w,
                            image_h=h,
                        ) as token:
                            t_gen = __import__("time").perf_counter()
                            caption = generate_caption(img, processor, model, max_new_tokens=max_tokens)
                            token.set_gen_time(__import__("time").perf_counter() - t_gen)
                            token.set_caption(caption)
                        results.append({"File": fname, "Caption": caption})
                    except Exception as exc:
                        errors.append(f"{fname}: {exc}")
                        results.append({"File": fname, "Caption": f"⚠️ {exc}"})

            progress.empty()
            st.success(f"Done! **{len(results)}** image(s) processed. Errors: **{len(errors)}**.")
            st.dataframe(results, use_container_width=True)

            import csv as _csv, io as _io
            buf = _io.StringIO()
            writer = _csv.DictWriter(buf, fieldnames=["File", "Caption"])
            writer.writeheader(); writer.writerows(results)
            st.download_button("⬇️ Download CSV", data=buf.getvalue(),
                               file_name="captions.csv", mime="text/csv")

            if errors:
                with st.expander("⚠️ Errors"):
                    for e in errors: st.text(e)