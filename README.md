# ImageCap — AI Image Captioning with Full Observability
## Author: Ojas Phadake
### Roll No: CH22B007

**DA5402 Assignment 5 · Observability with Prometheus & Grafana**

An end-to-end observable AI application: a CPU-only image captioning
service (BLIP-base) instrumented with 25 Prometheus metrics, real-time
Grafana dashboards, and automated email alerting via AlertManager.

Video link: [here](proofs/dashboard_demo.mp4)
---

## Table of Contents

1. [Quick Start](#1-quick-start)
2. [Prerequisites](#2-prerequisites)
3. [Directory Structure](#3-directory-structure)
4. [Service Reference](#4-service-reference)
5. [Step-by-Step Setup](#5-step-by-step-setup)
6. [Viewing and Using the Stack](#6-viewing-and-using-the-stack)
7. [Mock Trial Run with simulate_load.py](#7-mock-trial-run-with-simulate_loadpy)
8. [Silence Manager — Maintenance Windows](#8-silence-manager--maintenance-windows)
9. [PromQL Query Reference](#9-promql-query-reference)
10. [Docker Compose (Alternative)](#10-docker-compose-alternative)
11. [Further Reading](#11-further-reading)

---

## 1. Quick Start

```bash
git clone <your-repo-url>
cd a5-observability

python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

cp .env.example .env          # edit SMTP credentials
chmod +x scripts/*.sh node_exporter/run_node_exporter.sh

# Terminal 1
./scripts/run_app.sh

# Terminal 2
./node_exporter/run_node_exporter.sh

# Terminal 3
./scripts/run_prometheus.sh

# Terminal 4
./scripts/run_alertmanager.sh

# Terminal 5
./scripts/run_grafana.sh
```

Then open http://localhost:8501 (app) and http://localhost:3002 (Grafana).

---

## 2. Prerequisites

| Requirement | Version | Notes |
|---|---|---|
| Python | 3.8+ | Tested on 3.8 and 3.10 |
| pip | any | Bundled with Python |
| curl | any | For downloading binaries |
| ~4 GB RAM | — | BLIP-base model needs ~1 GB RSS |
| ~3 GB disk | — | Model cache + Prometheus data |

**Python packages** (installed via `requirements.txt`):

```
streamlit>=1.35.0        # web UI
torch>=2.2.0             # CPU inference (no GPU needed)
transformers>=4.40.0     # BLIP / ViT-GPT2 models
Pillow>=10.0.0           # image handling
prometheus_client>=0.20.0 # /metrics endpoint
psutil>=5.9.0            # RSS memory polling
python-dotenv>=1.0.0     # .env loading
requests>=2.31.0         # used by simulate_load.py
```

Install:
```bash
python -m venv venv
source venv/bin/activate       # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

---

## 3. Directory Structure

```
a5-observability/
│
├── app/                        # Streamlit application
│   ├── main.py                 # Entry point — UI tabs, wires everything
│   ├── inference.py            # Model loading + caption generation
│   ├── utils.py                # ZIP handling, session helpers
│   ├── config.py               # Ports, model name, limits
│   └── metrics/
│       ├── metrics.py          # 25 Prometheus metric definitions
│       ├── middleware.py       # track_inference / track_bulk_batch
│       └── __init__.py
│
├── model/
│   └── load_model.py           # Pre-download + verify model weights
│
├── monitoring/
│   ├── prometheus/
│   │   ├── prometheus.yml      # Scrape config (3 targets)
│   │   └── rules.yml           # 7 recording + 14 alerting rules
│   ├── alertmanager/
│   │   ├── alertmanager.yml    # Email routing, 2-min repeat
│   │   └── templates/
│   │       └── email.tmpl      # HTML email templates
│   └── grafana/
│       ├── dashboards/
│       │   └── dashboard.json  # 20-panel dashboard (SUBMISSION FILE)
│       └── provisioning/
│           ├── datasources.yml # Auto-configure Prometheus datasource
│           └── dashboards.yml  # Auto-load dashboard on startup
│
├── node_exporter/
│   └── run_node_exporter.sh    # Auto-download + start node_exporter
│
├── scripts/
│   ├── run_app.sh              # Start Streamlit app
│   ├── run_prometheus.sh       # Auto-download + start Prometheus
│   ├── run_alertmanager.sh     # Auto-download + start AlertManager
│   ├── run_grafana.sh          # Auto-download + start Grafana
│   ├── simulate_load.py        # Generate synthetic load for testing
│   ├── silence_manager.sh      # Create/list/expire AlertManager silences
│   └── schedule_maintenance.sh # Recurring scheduled maintenance windows
│
├── docs/
│   ├── architecture.md         # System design + data flow diagrams
│   ├── metrics_explanation.md  # All 25 metrics documented with PromQL
│   └── alerting_logic.md       # Threshold justifications
│
├── proofs/                     # SUBMISSION EVIDENCE (add manually)
│   ├── email_alert.png         # Screenshot of received alert email
│   ├── alert_silence.png       # Screenshot of AlertManager silence UI
│   └── dashboard_demo.mp4      # 1-min dashboard recording
│
├── .env.example                # Environment variable template
├── requirements.txt            # Python dependencies
├── docker-compose.yml          # Docker alternative (monitoring stack only)
└── README.md                   # This file
```

For detailed explanation of metrics see [docs/metrics_explanation.md](docs/metrics_explanation.md).
For system architecture and data flow see [docs/architecture.md](docs/architecture.md).
For alert threshold justifications see [docs/alerting_logic.md](docs/alerting_logic.md).

---

## 4. Service Reference

| Service | Port | Script | What it does |
|---|---|---|---|
| **Streamlit App** | 8501 | `run_app.sh` | Web UI — Single and Bulk image captioning |
| **App Metrics** | 8000 | (auto, part of app) | Prometheus `/metrics` endpoint |
| **node_exporter** | 9100 | `run_node_exporter.sh` | Host CPU, RAM, Disk, Network metrics |
| **Prometheus** | 9091 | `run_prometheus.sh` | Metrics storage, rule evaluation, alerting |
| **AlertManager** | 9093 | `run_alertmanager.sh` | Alert routing, email, silences |
| **Grafana** | 3002 | `run_grafana.sh` | Real-time dashboards |
| **Simulator** | 8001 | `simulate_load.py` | Synthetic load (only while script runs) |

> **Note:** Port 9090 is occupied by a system-wide Prometheus on this cluster.
> Our Prometheus runs on **9091** with its own config and data directory.

---

## 5. Step-by-Step Setup

### Step 1 — Clone and install

```bash
git clone <your-repo-url>
cd a5-observability

python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### Step 2 — Configure email alerts

Copy the env template and fill in your Mailtrap credentials:

```bash
cp .env.example .env
```

Edit `.env`:
```
SMTP_HOST=sandbox.smtp.mailtrap.io
SMTP_PORT=587
SMTP_USERNAME=your_mailtrap_username
SMTP_PASSWORD=your_mailtrap_password
```

Then update `monitoring/alertmanager/alertmanager.yml` with the same values.

To get Mailtrap credentials (free):
1. Sign up at https://mailtrap.io
2. Go to **Email Testing → Inboxes → SMTP Settings**
3. Copy username and password

### Step 3 — (Optional) Pre-download model

```bash
python model/load_model.py
```

This downloads BLIP-base (~1 GB) to `~/.cache/huggingface/hub/` so the
first app startup is faster.

### Step 4 — Make scripts executable

```bash
chmod +x scripts/*.sh node_exporter/run_node_exporter.sh
```

### Step 5 — Kill any leftover processes

```bash
pkill -f "node_exporter"  2>/dev/null || true
pkill -f "alertmanager"   2>/dev/null || true
pkill -f "grafana"        2>/dev/null || true
pkill -f "streamlit"      2>/dev/null || true
lsof -ti:9091 | xargs kill -9 2>/dev/null || true
sleep 3
```

### Step 6 — Start all services (5 terminals)

Open 5 separate terminals in the project root.

**Terminal 1 — Streamlit App**
```bash
source venv/bin/activate
./scripts/run_app.sh
```
Wait for: `You can now view your Streamlit app in your browser.`
Then open **http://localhost:8501** and click around once to initialise the metrics server.

Verify metrics are live:
```bash
curl -s http://localhost:8000/metrics | grep imagecap_requests_total
```

**Terminal 2 — node_exporter**
```bash
./node_exporter/run_node_exporter.sh
```
Wait for: `Listening on :9100`

**Terminal 3 — Prometheus**
```bash
source venv/bin/activate
./scripts/run_prometheus.sh
```
First run downloads the binary (~80 MB). Wait for: `Server is ready to receive web requests.`

Verify all targets are UP:
```bash
curl -s http://localhost:9091/api/v1/targets | python3 -m json.tool | grep '"health"'
# Should show "health": "up" three times
```

**Terminal 4 — AlertManager**
```bash
./scripts/run_alertmanager.sh
```
First run downloads the binary (~25 MB). Wait for: `Listening address :9093`

**Terminal 5 — Grafana**
```bash
./scripts/run_grafana.sh
```
First run downloads the binary (~100 MB). Wait for: `HTTP server listen`

### Step 7 — Import the Grafana dashboard

1. Open **http://localhost:3002** — login: `admin` / `admin`, click **Skip**
2. Left sidebar → **Connections → Data sources**
3. Confirm **Prometheus** datasource points to `http://localhost:9091`
   (if not: click it → change URL → Save & Test)
4. Left sidebar → **Dashboards → New → Import**
5. Upload `monitoring/grafana/dashboards/dashboard.json`
6. Select **Prometheus** datasource → **Import**

---

## 6. Viewing and Using the Stack

| What | URL |
|---|---|
| Streamlit App | http://localhost:8501 |
| Raw Prometheus metrics | http://localhost:8000/metrics |
| Prometheus UI + PromQL | http://localhost:9091 |
| Prometheus Targets | http://localhost:9091/targets |
| Prometheus Alerts | http://localhost:9091/alerts |
| AlertManager UI | http://localhost:9093 |
| AlertManager Silences | http://localhost:9093/#/silences |
| Grafana Dashboard | http://localhost:3002/d/imagecap-a5-v1 |

### Writing PromQL queries

Go to **http://localhost:9091/graph**, type a query, and click **Execute**.
Switch to the **Graph** tab for a time-series view.

Example queries:
```promql
# Images per second
sum by (mode) (rate(imagecap_images_processed_total[2m]))

# p95 latency
histogram_quantile(0.95, sum by (le) (rate(imagecap_inference_latency_seconds_bucket[5m])))

# Error ratio
sum(rate(imagecap_errors_total[2m])) / sum(rate(imagecap_requests_total[2m]))

# Host CPU %
100 - (avg(rate(node_cpu_seconds_total{mode="idle"}[2m])) * 100)

# App memory in MB
imagecap_memory_usage_bytes / 1024 / 1024
```

Once a query works in Prometheus, you can use the same expression in a
Grafana panel: click any panel → **Edit** → change the query in the
**Metrics** tab.

---

## 7. Mock Trial Run with simulate_load.py

The simulator exercises the model and records metrics on port 8001 so
you can see the Grafana dashboard populate without manual image uploads.

### Run 20 single-mode inferences

```bash
source venv/bin/activate
python scripts/simulate_load.py --count 20 --mode single
```

Output:
```
[sim] Loading model (this takes ~5–30s on first run)...
[sim] Model ready. Running 20 single inference(s)...

  [  1/20] ✓  a grey and white image of a circle and a square
  [  2/20] ✓  a colorful abstract painting with circles and squares
  ...
  [ 20/20] ✓  a orange circle on a blue background

[sim] Done. 20 images in 87.3s (0.23 img/s)
[sim] Keeping metrics server alive for 120s so Prometheus can scrape...
[sim] Press Ctrl+C to stop early.
```

**Do not press Ctrl+C yet.** Prometheus needs ~15 seconds to scrape port
8001. After that you will see data in Grafana within 5 seconds.

### Run 10 bulk-mode inferences

```bash
python scripts/simulate_load.py --count 10 --mode bulk
```

### Verify data reached Prometheus

```bash
curl -s "http://localhost:9091/api/v1/query?query=imagecap_images_processed_total" \
  | python3 -m json.tool | grep '"value"'
```

Should show non-zero values from both `imagecap-app` and `imagecap-simulator`.

### Trigger CPU alert for screenshots

```bash
# Run 40 bulk inferences — will spike CPU above 80% on most machines
python scripts/simulate_load.py --count 40 --mode bulk
```

Watch http://localhost:9091/alerts — `HighCPUUsage` should fire within
2 minutes. AlertManager will send an email to your configured address.

---

## 8. Silence Manager — Maintenance Windows

```bash
# Silence ALL alerts for 1 hour (maintenance window)
./scripts/silence_manager.sh maintenance 1h

# Snooze one specific alert for 2 hours
./scripts/silence_manager.sh snooze HighDiskUsage 2h

# Snooze all warning-level alerts for 30 minutes
./scripts/silence_manager.sh snooze-sev warning 30m

# List active silences (get IDs)
./scripts/silence_manager.sh list

# Expire a silence early
./scripts/silence_manager.sh expire <silence-id>

# Show firing alerts and active silences together
./scripts/silence_manager.sh status
```

Silences are also visible and manageable at **http://localhost:9093/#/silences**.

For a **recurring scheduled maintenance window** (e.g. every night at 02:00):
```bash
./scripts/schedule_maintenance.sh --hour 2 --minute 0 --duration 30m
```

---

## 9. PromQL Query Reference

See [docs/metrics_explanation.md](docs/metrics_explanation.md) for the
full list of metrics. Key queries for the dashboard:

```promql
# Throughput
sum by (mode) (rate(imagecap_images_processed_total[2m]))

# Error ratio
sum by (mode) (rate(imagecap_errors_total[2m]))
/ (sum by (mode) (rate(imagecap_requests_total[2m])) > 0)

# p50 / p95 / p99 latency
histogram_quantile(0.95,
  sum by (mode, le) (rate(imagecap_inference_latency_seconds_bucket[5m])))

# Average caption length
rate(imagecap_caption_length_chars_sum[5m])
/ rate(imagecap_caption_length_chars_count[5m])

# CPU utilisation
100 - (avg by (instance) (rate(node_cpu_seconds_total{mode="idle"}[2m])) * 100)

# Memory used %
100 * (1 - node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes)

# Firing alerts
ALERTS{alertstate="firing"}
```

---

## 10. Docker Compose (Alternative)

If Docker is available, the monitoring stack (node_exporter, Prometheus,
AlertManager, Grafana) can be started with one command. The Streamlit
app still runs natively because it requires the HuggingFace model.

```bash
# Start monitoring stack
docker compose up -d

# Check all containers are healthy
docker compose ps

# View logs
docker compose logs -f prometheus

# Stop everything
docker compose down
```

Then start the app natively as usual:
```bash
./scripts/run_app.sh
```

---

## 11. Further Reading

| Document | Contents |
|---|---|
| [docs/architecture.md](docs/architecture.md) | System design, component responsibilities, data flow diagrams, port reference |
| [docs/metrics_explanation.md](docs/metrics_explanation.md) | All 25 metrics documented: what each measures, labels, PromQL patterns |
| [docs/alerting_logic.md](docs/alerting_logic.md) | Threshold selection justification, inhibition rules, AI-generated PromQL attribution |

---

## Submission Checklist

- [ ] `monitoring/grafana/dashboards/dashboard.json` — exported dashboard
- [ ] `proofs/email_alert.png` — screenshot of received alert email
- [ ] `proofs/alert_silence.png` — screenshot of AlertManager silence UI
- [ ] `proofs/dashboard_demo.mp4` — 1-minute dashboard recording at 5s refresh
- [ ] GitHub repo with all code committed