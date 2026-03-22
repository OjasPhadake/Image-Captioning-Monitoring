# Alerting Logic — Threshold Justification

All thresholds were selected based on empirical observations of BLIP-base
running on CPU and are documented here as required by the assignment rubric.

---

## How the alerting pipeline works

```
App metrics (port 8000)  ──┐
node_exporter (port 9100)  ├──► Prometheus (9091) ──► rules.yml ──► AlertManager (9093) ──► Email
Simulator (port 8001)    ──┘         ↑
                                evaluation_interval: 2m
```

Prometheus evaluates every rule in `rules.yml` every **2 minutes**.
When a rule's `expr` is true for longer than its `for` duration,
Prometheus marks it FIRING and pushes it to AlertManager.
AlertManager then routes it to the correct email receiver and
re-sends every `repeat_interval` (2 minutes) while it keeps firing.

---

## Inference Latency

| Metric | Observed baseline (BLIP-base, CPU) | Threshold | Justification |
|---|---|---|---|
| p50 latency | 3–5 s | — | Reference baseline |
| p95 latency | 7–9 s | **15 s warning** | ≈2× observed p95 baseline |
| Anomaly | — | **p95 > 3× rolling p50** | Statistically anomalous deviation |

**How measured:** 50 single-image captions via `simulate_load.py`, then
read `histogram_quantile(0.95, ...)` directly from Prometheus at
http://localhost:9091/graph.

---

## CPU Usage

| Threshold | Level | Justification |
|---|---|---|
| > 80% for 2 min | Warning | BLIP bulk peaks at ~65–70%; 80% leaves headroom before scheduler throttling |
| > 95% for 1 min | Critical | At 95%+ the OS scheduler stalls new I/O; latency degrades catastrophically |

Measured by running `simulate_load.py --count 40 --mode bulk` and
watching `job:node_cpu_usage_percent:rate2m` in Prometheus.

---

## Memory

| Threshold | Level | Justification |
|---|---|---|
| > 85% system RAM | Warning | BLIP-base model ~1 GB RSS; 15% headroom prevents swap pressure |
| > 95% system RAM | Critical | OOM kill territory |
| App RSS grows > 500 MB in 10 min | Warning | BLIP weights are static; growth implies leaked tensors or accumulated PIL images |

---

## Error Rate

| Threshold | Level | Justification |
|---|---|---|
| > 10% for 2 min | Warning | Up to 10% may be user error (corrupt/unsupported images) |
| > 40% for 1 min | Critical | Majority of requests failing = effectively degraded service |

---

## Disk

| Threshold | Level | Justification |
|---|---|---|
| > 85% for 5 min | Warning | ZIPs up to 50 MB each + HuggingFace model cache ~1 GB |

---

## Alert Groups and Inhibition

| Inhibition rule | Effect |
|---|---|
| `AppDown` (critical) fires | Suppresses all other `team=app` warnings — no point alerting on latency if the app is down |
| `CriticalCPUUsage` fires | Suppresses `HighCPUUsage` — avoids duplicate emails for the same condition |
| `CriticalMemoryUsage` fires | Suppresses `HighMemoryUsage` |
| `CriticalErrorRate` fires | Suppresses `HighErrorRate` and `ErrorSpike` |

---

## AI-Generated PromQL Attribution

The following expressions were AI-assisted. Prompts are noted as required
by the assignment's Fair Use policy.

```yaml
# In rules.yml — InferenceLatencyAnomaly
# Prompt: "alert when p95 latency is more than 3x the rolling p50 baseline"
expr: |
  histogram_quantile(0.95, sum by (mode, le) (rate(...[5m])))
  > 3 * histogram_quantile(0.50, sum by (mode, le) (rate(...[30m])))
```

All threshold values (15 s, 80%, 85%, 10%, 40%) were manually justified
based on observed CPU behaviour on this specific machine.