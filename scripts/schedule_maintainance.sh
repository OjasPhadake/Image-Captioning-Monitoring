#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# schedule_maintenance.sh — schedule a recurring maintenance window.
# Runs as a background loop: at the scheduled time every day, it creates
# a silence in AlertManager for the specified duration.
#
# Usage:
#   chmod +x scripts/schedule_maintenance.sh
#
#   # Silence everything every day at 02:00 for 30 minutes
#   ./scripts/schedule_maintenance.sh --hour 2 --minute 0 --duration 30m
#
#   # Silence HighDiskUsage every day at 23:00 for 1 hour
#   ./scripts/schedule_maintenance.sh --hour 23 --duration 1h --alert HighDiskUsage
# ─────────────────────────────────────────────────────────────────────────────
set -euo pipefail

AM_URL="http://localhost:9093"
AUTHOR="scheduled-maintenance"
HOUR=2
MINUTE=0
DURATION="30m"
ALERT_FILTER=".*"   # regex — ".*" matches everything

while [[ $# -gt 0 ]]; do
  case "$1" in
    --hour)     HOUR="$2";    shift 2 ;;
    --minute)   MINUTE="$2";  shift 2 ;;
    --duration) DURATION="$2";shift 2 ;;
    --alert)    ALERT_FILTER="$2"; shift 2 ;;
    *) echo "Unknown arg $1"; exit 1 ;;
  esac
done

_seconds_from_duration() {
  local input="$1"
  if   [[ "$input" =~ ^([0-9]+)m$ ]]; then echo $(( ${BASH_REMATCH[1]} * 60 ))
  elif [[ "$input" =~ ^([0-9]+)h$ ]]; then echo $(( ${BASH_REMATCH[1]} * 3600 ))
  elif [[ "$input" =~ ^([0-9]+)d$ ]]; then echo $(( ${BASH_REMATCH[1]} * 86400 ))
  else echo 1800; fi
}

_create_silence() {
  local dur_secs
  dur_secs=$(_seconds_from_duration "$DURATION")
  local start end
  start=$(date -u +"%Y-%m-%dT%H:%M:%S.000Z")
  end=$(date -u -d "+${dur_secs} seconds" +"%Y-%m-%dT%H:%M:%S.000Z" 2>/dev/null \
        || date -u -v+${dur_secs}S +"%Y-%m-%dT%H:%M:%S.000Z")

  local is_regex="true"
  if [[ "$ALERT_FILTER" != ".*" ]]; then
    is_regex="false"
  fi

  local payload
  payload=$(cat <<JSON
{
  "matchers": [
    { "name": "alertname", "value": "${ALERT_FILTER}", "isRegex": ${is_regex}, "isEqual": true }
  ],
  "startsAt":  "${start}",
  "endsAt":    "${end}",
  "createdBy": "${AUTHOR}",
  "comment":   "Scheduled maintenance window — ${DURATION} starting ${start}"
}
JSON
)

  local response sid
  response=$(curl -s -X POST \
    -H "Content-Type: application/json" \
    -d "$payload" \
    "${AM_URL}/api/v2/silences")
  sid=$(echo "$response" | python3 -c "import sys,json; print(json.load(sys.stdin)['silenceID'])" 2>/dev/null || echo "error")

  echo "[$(date)] Maintenance window created: ID=${sid}, ends=${end}, filter='${ALERT_FILTER}'"
}

echo "[$(date)] Maintenance scheduler started."
echo "  Window : every day at $(printf '%02d:%02d' $HOUR $MINUTE)"
echo "  Duration: ${DURATION}"
echo "  Filter  : alertname=~'${ALERT_FILTER}'"
echo "  Press Ctrl+C to stop."
echo ""

while true; do
  current_hour=$(date +%-H)
  current_minute=$(date +%-M)

  if [[ "$current_hour" -eq "$HOUR" && "$current_minute" -eq "$MINUTE" ]]; then
    _create_silence
    # Sleep 61 seconds to avoid creating duplicate silences in the same minute
    sleep 61
  else
    # Check every 30 seconds
    sleep 30
  fi
done