# System Architecture — ImageCap Observability Stack

## Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                        User / Browser                           │
│              http://localhost:8501  (Streamlit UI)              │
└───────────────────────────┬─────────────────────────────────────┘
                            │ upload image / ZIP
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│                  Streamlit App  (port 8501)                     │
│                                                                 │
│  ┌─────────────┐   ┌──────────────┐   ┌─────────────────────┐  │
│  │  main.py    │──►│ inference.py │──►│ BLIP / ViT-GPT2     │  │
│  │  (UI tabs)  │   │ (captions)   │   │ (CPU-only model)    │  │
│  └─────────────┘   └──────────────┘   └─────────────────────┘  │
│         │                                                       │
│         ▼                                                       │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │  metrics/  (prometheus_client)                           │   │
│  │  metrics.py   — 25 metric definitions                   │   │
│  │  middleware.py — track_inference / track_bulk_batch      │   │
│  └─────────────────────────┬────────────────────────────────┘   │
│                            │ /metrics                           │
└────────────────────────────┼────────────────────────────────────┘
                             │ scrape :8000
          ┌──────────────────┼─────────────────────┐
          │                  │                     │
          ▼                  ▼                     ▼
  ┌───────────────┐  ┌───────────────┐   ┌─────────────────┐
  │  node_exporter│  │  Simulator    │   │   Prometheus    │
  │  (port 9100)  │  │  (port 8001)  │   │   (port 9091)   │
  │  CPU/RAM/Disk │  │  load testing │   │                 │
  └───────────────┘  └───────────────┘   │  rules.yml      │
          │ scrape :9100                  │  recording rules│
          └──────────────────────────────►│  alert rules    │
                                          └────────┬────────┘
                                                   │ firing alerts
                                                   ▼
                                         ┌─────────────────┐
                                         │  AlertManager   │
                                         │  (port 9093)    │
                                         │                 │
                                         │  routing rules  │
                                         │  inhibitions    │
                                         │  silences       │
                                         └────────┬────────┘
                                                  │ SMTP
                                                  ▼
                                         ┌─────────────────┐
                                         │  Mailtrap /     │
                                         │  Email inbox    │
                                         └─────────────────┘
                                                  ▲
                                         ┌─────────────────┐
                                         │    Grafana      │
                                         │  (port 3002)    │
                                         │                 │
                                         │  20 panels      │
                                         │  6 rows         │
                                         │  5s refresh     │
                                         └─────────────────┘
                                           queries :9091
```

---

## Component Responsibilities

### Streamlit App (`:8501` + `:8000`)
- Serves the web UI with Single and Bulk tabs
- Loads BLIP-base model once via `@st.cache_resource`
- Exposes Prometheus `/metrics` on port **8000** via `prometheus_client`
- Every image upload goes through `track_inference()` which atomically
  records latency, errors, image size, caption length, and byte count

### node_exporter (`:9100`)
- Collects host-level metrics: CPU per core, RAM, disk, network, load average
- Runs as a standalone binary, no root required
- Provides the system-side data that correlates with app-level spikes

### Prometheus (`:9091`)
- Scrapes three targets every 10–15 s: app (:8000), simulator (:8001), node_exporter (:9100)
- Evaluates 7 recording rules and 14 alerting rules every **2 minutes**
- Stores time-series data in `/tmp/prometheus_data_imagecap`
- Pushes firing alerts to AlertManager

### AlertManager (`:9093`)
- Receives alerts from Prometheus
- Routes by severity (critical → immediate 2 min repeat, warning → 2 min repeat)
- Applies inhibition rules to suppress redundant alerts
- Sends HTML email via SMTP (Mailtrap sandbox)
- Supports silences via API (`silence_manager.sh`) and UI

### Grafana (`:3002`)
- Queries Prometheus at `:9091` for all dashboard data
- Auto-provisioned datasource and dashboard via `monitoring/grafana/provisioning/`
- 5-second auto-refresh, 30-minute default time window
- 20 panels across 6 rows following the 7 Commandments of Plotting

### simulate_load.py
- Runs inference in a separate process, exposes metrics on `:8001`
- Added as a scrape target in `prometheus.yml` so its metrics appear in Grafana
- Use for load testing and triggering alerts before demos

---

## Data Flow: Single Image Caption

```
Browser uploads JPEG
      │
      ▼
main.py: track_inference(mode="single", ...)
      │   ├── REQUESTS_TOTAL.inc()
      │   ├── IMAGE_SIZE_BYTES.observe(bytes)
      │   ├── ACTIVE_REQUESTS.inc()
      │   │
      │   ▼
      │  inference.py: generate_caption()
      │   └── BLIP processor + model.generate()
      │
      ├── INFERENCE_LATENCY.observe(elapsed)
      ├── IMAGES_PROCESSED.inc()
      ├── CAPTION_LENGTH.observe(len(caption))
      └── ACTIVE_REQUESTS.dec()

15 seconds later:
  Prometheus scrapes :8000/metrics
  → stores imagecap_inference_latency_seconds_bucket{...}

2 minutes later:
  Prometheus evaluates rules.yml
  → if p95 > 15s: fires HighInferenceLatency → AlertManager → email
```

---

## Port Reference

| Port | Service | Purpose |
|------|---------|---------|
| 8501 | Streamlit | Web UI |
| 8000 | App metrics | Prometheus scrape target |
| 8001 | Simulator metrics | Prometheus scrape target (only while simulator runs) |
| 9100 | node_exporter | System metrics |
| 9091 | Prometheus | Metrics storage + alerting (YOUR instance) |
| 9090 | System Prometheus | Cluster-wide Prometheus (do not modify) |
| 9093 | AlertManager | Alert routing + silences |
| 3002 | Grafana | Dashboard UI |