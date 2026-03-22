#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# silence_manager.sh — Create, list, and expire AlertManager silences
# for maintenance windows and alert snoozing.
#
# Usage:
#   ./scripts/silence_manager.sh maintenance   # silence ALL alerts for 1 hour
#   ./scripts/silence_manager.sh snooze <alertname> [duration]  # snooze one alert
#   ./scripts/silence_manager.sh snooze HighDiskUsage 30m
#   ./scripts/silence_manager.sh snooze CriticalCPUUsage 2h
#   ./scripts/silence_manager.sh list          # list all active silences
#   ./scripts/silence_manager.sh expire <id>   # expire a silence immediately
#   ./scripts/silence_manager.sh status        # show firing alerts + silences
# ─────────────────────────────────────────────────────────────────────────────
set -euo pipefail

AM_URL="http://localhost:9093"
AUTHOR="imagecap-ops"

# ── helpers ───────────────────────────────────────────────────────────────────

_now_utc()      { date -u +"%Y-%m-%dT%H:%M:%S.000Z"; }

_future_utc() {
  # $1 = duration string like 30m, 2h, 1d
  local input="$1"
  local seconds=0
  if [[ "$input" =~ ^([0-9]+)m$ ]]; then
        seconds=$(( ${BASH_REMATCH[1]} * 60 ))
  elif [[ "$input" =~ ^([0-9]+)h$ ]]; then
        seconds=$(( ${BASH_REMATCH[1]} * 3600 ))
  elif [[ "$input" =~ ^([0-9]+)d$ ]]; then
        seconds=$(( ${BASH_REMATCH[1]} * 86400 ))
  else
    echo "ERROR: unrecognised duration '$input'. Use 30m, 2h, 1d." >&2
    exit 1
  fi
  date -u -d "+${seconds} seconds" +"%Y-%m-%dT%H:%M:%S.000Z" 2>/dev/null \
    || date -u -v+${seconds}S +"%Y-%m-%dT%H:%M:%S.000Z"   # macOS fallback
}

_post_silence() {
  local payload="$1"
  local response
  response=$(curl -s -X POST \
    -H "Content-Type: application/json" \
    -d "$payload" \
    "${AM_URL}/api/v2/silences")
  local sid
  sid=$(echo "$response" | python3 -c "import sys,json; print(json.load(sys.stdin)['silenceID'])" 2>/dev/null || echo "")
  if [ -z "$sid" ]; then
    echo "ERROR: Failed to create silence. AlertManager response:"
    echo "$response"
    exit 1
  fi
  echo "$sid"
}

_check_am() {
  if ! curl -sf "${AM_URL}/-/ready" > /dev/null 2>&1; then
    echo "ERROR: AlertManager not reachable at ${AM_URL}"
    echo "       Run ./scripts/run_alertmanager.sh first."
    exit 1
  fi
}

# ── commands ──────────────────────────────────────────────────────────────────

cmd_maintenance() {
  local duration="${1:-1h}"
  local start end comment
  start=$(_now_utc)
  end=$(_future_utc "$duration")
  comment="Maintenance window — all alerts silenced for ${duration}"

  echo "Creating maintenance window silence for ${duration}..."

  local payload
  payload=$(cat <<JSON
{
  "matchers": [
    { "name": "alertname", "value": ".*", "isRegex": true, "isEqual": true }
  ],
  "startsAt":  "${start}",
  "endsAt":    "${end}",
  "createdBy": "${AUTHOR}",
  "comment":   "${comment}"
}
JSON
)
  local sid
  sid=$(_post_silence "$payload")

  echo ""
  echo "  ✓ Maintenance window created"
  echo "  Silence ID : ${sid}"
  echo "  Start      : ${start}"
  echo "  End        : ${end}"
  echo "  Duration   : ${duration}"
  echo ""
  echo "  All alerts will be suppressed until ${end}."
  echo "  To expire early: ./scripts/silence_manager.sh expire ${sid}"
  echo ""
  echo "  View in UI: ${AM_URL}/#/silences"
}

cmd_snooze() {
  local alertname="${1:-}"
  local duration="${2:-30m}"

  if [ -z "$alertname" ]; then
    echo "Usage: $0 snooze <alertname> [duration]"
    echo "       $0 snooze HighDiskUsage 2h"
    echo ""
    echo "Available alert names:"
    curl -s "${AM_URL}/api/v2/alerts" \
      | python3 -c "
import sys, json
alerts = json.load(sys.stdin)
names = sorted(set(a['labels'].get('alertname','?') for a in alerts))
for n in names: print('  -', n)
" 2>/dev/null || echo "  (no firing alerts right now)"
    exit 1
  fi

  local start end comment
  start=$(_now_utc)
  end=$(_future_utc "$duration")
  comment="Snoozed ${alertname} for ${duration} by ${AUTHOR}"

  echo "Snoozing alert '${alertname}' for ${duration}..."

  local payload
  payload=$(cat <<JSON
{
  "matchers": [
    { "name": "alertname", "value": "${alertname}", "isRegex": false, "isEqual": true }
  ],
  "startsAt":  "${start}",
  "endsAt":    "${end}",
  "createdBy": "${AUTHOR}",
  "comment":   "${comment}"
}
JSON
)
  local sid
  sid=$(_post_silence "$payload")

  echo ""
  echo "  ✓ Snooze created for '${alertname}'"
  echo "  Silence ID : ${sid}"
  echo "  Expires at : ${end}"
  echo ""
  echo "  To expire early: ./scripts/silence_manager.sh expire ${sid}"
  echo "  View in UI: ${AM_URL}/#/silences"
}

cmd_snooze_severity() {
  local severity="${1:-warning}"
  local duration="${2:-1h}"
  local start end
  start=$(_now_utc)
  end=$(_future_utc "$duration")

  echo "Snoozing all '${severity}' alerts for ${duration}..."

  local payload
  payload=$(cat <<JSON
{
  "matchers": [
    { "name": "severity", "value": "${severity}", "isRegex": false, "isEqual": true }
  ],
  "startsAt":  "${start}",
  "endsAt":    "${end}",
  "createdBy": "${AUTHOR}",
  "comment":   "Snooze all ${severity} alerts for ${duration}"
}
JSON
)
  local sid
  sid=$(_post_silence "$payload")

  echo "  ✓ All '${severity}' alerts snoozed until ${end}"
  echo "  Silence ID: ${sid}"
}

cmd_list() {
  echo "─────────────────────────────────────────────────────"
  echo "  Active Silences in AlertManager"
  echo "─────────────────────────────────────────────────────"
  curl -s "${AM_URL}/api/v2/silences" | python3 -c "
import sys, json
silences = json.load(sys.stdin)
active = [s for s in silences if s['status']['state'] == 'active']
if not active:
    print('  No active silences.')
else:
    for s in active:
        matchers = ', '.join(
            f\"{m['name']}{'=~' if m['isRegex'] else '='}'{m['value']}'\"
            for m in s['matchers']
        )
        print(f\"  ID      : {s['id']}\")
        print(f\"  Matches : {matchers}\")
        print(f\"  Ends at : {s['endsAt']}\")
        print(f\"  Comment : {s['comment']}\")
        print(f\"  Author  : {s['createdBy']}\")
        print()
"
}

cmd_expire() {
  local sid="${1:-}"
  if [ -z "$sid" ]; then
    echo "Usage: $0 expire <silence-id>"
    echo ""
    cmd_list
    exit 1
  fi

  local response
  response=$(curl -s -o /dev/null -w "%{http_code}" \
    -X DELETE "${AM_URL}/api/v2/silence/${sid}")

  if [ "$response" = "200" ]; then
    echo "  ✓ Silence ${sid} expired successfully."
  else
    echo "  ERROR: HTTP ${response} — silence may not exist or already expired."
    echo "  Run '$0 list' to see active silence IDs."
  fi
}

cmd_status() {
  echo "─────────────────────────────────────────────────────"
  echo "  Firing Alerts"
  echo "─────────────────────────────────────────────────────"
  curl -s "${AM_URL}/api/v2/alerts" | python3 -c "
import sys, json
alerts = json.load(sys.stdin)
firing = [a for a in alerts if a['status']['state'] == 'active']
if not firing:
    print('  No firing alerts.')
else:
    for a in firing:
        name = a['labels'].get('alertname', '?')
        sev  = a['labels'].get('severity', '?')
        sil  = a['status']['silencedBy']
        silenced = f' [SILENCED by {sil}]' if sil else ''
        print(f'  {name} ({sev}){silenced}')
"
  echo ""
  cmd_list
}

# ── dispatch ──────────────────────────────────────────────────────────────────

_check_am

case "${1:-help}" in
  maintenance)  cmd_maintenance  "${2:-1h}" ;;
  snooze)       cmd_snooze       "${2:-}"   "${3:-30m}" ;;
  snooze-sev)   cmd_snooze_severity "${2:-warning}" "${3:-1h}" ;;
  list)         cmd_list ;;
  expire)       cmd_expire "${2:-}" ;;
  status)       cmd_status ;;
  *)
    echo "ImageCap Silence Manager"
    echo ""
    echo "Usage:"
    echo "  $0 maintenance [duration]           Silence ALL alerts (default: 1h)"
    echo "  $0 snooze <alertname> [duration]    Snooze one alert (default: 30m)"
    echo "  $0 snooze-sev <severity> [duration] Snooze by severity (default: 1h)"
    echo "  $0 list                             List active silences"
    echo "  $0 expire <silence-id>              Expire a silence immediately"
    echo "  $0 status                           Show firing alerts + silences"
    echo ""
    echo "Duration format: 30m, 2h, 1d"
    echo ""
    echo "Examples:"
    echo "  $0 maintenance 2h                   # silence everything for 2 hours"
    echo "  $0 snooze HighDiskUsage 4h          # snooze disk alert for 4 hours"
    echo "  $0 snooze-sev warning 30m           # snooze all warnings for 30 min"
    echo "  $0 expire abc-123-def               # un-silence immediately"
    ;;
esac