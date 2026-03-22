# Metrics Explanation

All 25 metrics defined in `app/metrics/metrics.py`, grouped by type.
Each entry documents what it measures, why it matters, and the labels
used for slicing and dicing in PromQL / Grafana.

---

## Counters (9 metrics)

Counters only go up. They are reset to 0 when the app restarts.
Use `rate(metric[window])` in PromQL to get per-second rates.

| Metric | Labels | What it measures | Why it matters |
|---|---|---|---|
| `imagecap_images_processed_total` | mode, client_ip, session_id | Images successfully captioned | Primary throughput signal |
| `imagecap_errors_total` | mode, error_type, client_ip, session_id | Failed caption attempts | Error rate and type breakdown |
| `imagecap_requests_total` | mode, client_ip, session_id | All requests received (before processing) | Demand signal; request - processed = drop rate |
| `imagecap_zip_files_processed_total` | client_ip, session_id | ZIP files submitted for bulk mode | Bulk usage tracking |
| `imagecap_bytes_processed_total` | mode | Cumulative bytes of image data | Data volume; correlates with disk I/O |
| `imagecap_captions_generated_total` | mode, session_id | Captions actually produced | Confirms end-to-end success |
| `imagecap_model_reloads_total` | — | Model reload events | Unexpected reloads cause latency spikes |
| `imagecap_unsupported_format_total` | extension, mode | Files rejected for bad format | User error signal; high count → add format guidance |
| `imagecap_retries_total` | mode, session_id | Inference retry attempts | Reliability signal |

### Custom Labels Explained

- **`mode`**: `"single"` or `"bulk"` — lets us compare per-mode behaviour in Grafana
- **`client_ip`**: remote IP of the browser session — tracks which client is generating load
- **`session_id`**: 8-character Streamlit session UUID — correlates all requests from one user
- **`error_type`**: Python exception class name (e.g. `ValueError`, `RuntimeError`) — helps distinguish user errors from model failures
- **`extension`**: file extension of rejected uploads (e.g. `.pdf`, `.docx`)

---

## Gauges (8 metrics)

Gauges can go up or down. They represent the current state at scrape time.

| Metric | Labels | What it measures | Why it matters |
|---|---|---|---|
| `imagecap_active_requests` | — | Requests currently in-flight | Non-zero for > 5 min triggers stuck-request alert |
| `imagecap_model_load_duration_seconds` | — | How long the model took to load (one-shot) | Cold-start latency; useful for capacity planning |
| `imagecap_memory_usage_bytes` | — | RSS of the Streamlit process | Model memory footprint; growing value = memory leak |
| `imagecap_last_inference_latency_seconds` | mode | Most recent inference duration | Instant latency signal (no need to query histogram) |
| `imagecap_bulk_queue_size` | — | Images still waiting in current bulk job | Queue not draining = CPU overloaded |
| `imagecap_model_loaded` | — | 1 = model in memory, 0 = not loaded | First-request latency warning |
| `imagecap_uptime_seconds` | — | Seconds since app started | Restart detection; rising memory + high uptime = leak |
| `imagecap_last_error_timestamp` | mode | Unix timestamp of last error | `time() - last_error_timestamp` = time since last error |

---

## Histograms (4 metrics)

Histograms record observations in pre-defined buckets and expose
`_bucket`, `_sum`, and `_count` suffixes. Use `histogram_quantile()`
in PromQL for percentile calculations.

| Metric | Labels | Buckets | What it measures |
|---|---|---|---|
| `imagecap_inference_latency_seconds` | mode, client_ip, session_id | 0.1, 0.25, 0.5, 1, 2, 4, 8, 16, 32 s | End-to-end time per image (decode + inference + encode) |
| `imagecap_image_size_bytes` | mode | 1KB, 10KB, 100KB, 512KB, 1MB, 5MB | Distribution of uploaded image file sizes |
| `imagecap_caption_generation_seconds` | mode | 0.05, 0.1, 0.25, 0.5, 1, 2, 4, 8, 16 s | Pure model forward-pass time (excludes I/O) |
| `imagecap_bulk_images_per_zip` | — | 1, 2, 5, 10, 20, 50, 100, 200 | Images found in each ZIP file |

### Useful PromQL patterns

```promql
# p95 inference latency by mode
histogram_quantile(0.95,
  sum by (mode, le) (rate(imagecap_inference_latency_seconds_bucket[5m]))
)

# Average image size
rate(imagecap_image_size_bytes_sum[5m])
/ rate(imagecap_image_size_bytes_count[5m])

# Fraction of images with latency > 8s
sum(rate(imagecap_inference_latency_seconds_bucket{le="8.0"}[5m]))
/ sum(rate(imagecap_inference_latency_seconds_count[5m]))
```

---

## Summaries (4 metrics)

Summaries expose `_sum` and `_count` suffixes (no client-side quantiles
in our implementation — we use histograms for those). Use `_sum / _count`
for averages.

| Metric | Labels | What it measures |
|---|---|---|
| `imagecap_caption_length_chars` | mode | Character count of each caption produced |
| `imagecap_bulk_batch_processing_seconds` | client_ip, session_id | Total wall-clock time for a complete ZIP batch |
| `imagecap_image_width_pixels` | mode | Width in pixels of each processed image |
| `imagecap_image_height_pixels` | mode | Height in pixels of each processed image |

### Useful PromQL patterns

```promql
# Average caption length by mode
rate(imagecap_caption_length_chars_sum[5m])
/ rate(imagecap_caption_length_chars_count[5m])

# Average bulk batch duration
rate(imagecap_bulk_batch_processing_seconds_sum[10m])
/ rate(imagecap_bulk_batch_processing_seconds_count[10m])

# Average image dimensions
rate(imagecap_image_width_pixels_sum[5m])
/ rate(imagecap_image_width_pixels_count[5m])
```

---

## Recording Rules (pre-computed metrics)

These are defined in `monitoring/prometheus/rules.yml` and computed
every 2 minutes to speed up Grafana queries.

| Recording rule | Source expression | Purpose |
|---|---|---|
| `job:imagecap_request_rate:rate2m` | `rate(imagecap_requests_total[2m])` | Fast request rate for dashboards |
| `job:imagecap_error_ratio:rate2m` | errors / requests | Error ratio without division-by-zero |
| `job:imagecap_inference_latency_p95:rate5m` | `histogram_quantile(0.95, ...)` | Pre-computed p95 latency |
| `job:imagecap_inference_latency_p50:rate5m` | `histogram_quantile(0.50, ...)` | Pre-computed median latency |
| `job:node_cpu_usage_percent:rate2m` | `100 - idle%` | Host CPU % for alerting |
| `job:node_memory_used_percent:current` | `1 - available/total` | Host memory % for alerting |
| `job:node_disk_used_percent:current` | `1 - avail/size` | Disk % for alerting |