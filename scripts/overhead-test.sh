#!/usr/bin/env bash
# Monitoring overhead test (Phase 12.4, docs/12-dashboard-recommendations.md).
#
# Does the dashboard slow the model down? Runs the same requests with
# monitoring off and on, in pairs, and reports the change.
#
#   off: trashcan-dash and trashcan-sensord stopped
#   on:  both running, plus a stand-in for one open dashboard page (the same
#        API calls the page makes: /api/now every 2 s, history every 15 s,
#        summary and benchmarks every 60 s)
#
# Each condition runs one reading test (~4,000-token prompt, nothing cached,
# 1 token written) and one writing test (short prompt, 300 tokens written).
# The order alternates (off-on, on-off, ...) so warming up and heat do not
# always favour one side. llama-server and trashcan-fan keep running throughout.
# The services are put back as they were at the start, even after Ctrl+C.
#
# Usage: ./scripts/overhead-test.sh [tier] [pairs]     (default: quality-next 5)
# Time:  about 2.5 minutes per pair. Results go to docs/benchmarks.md and .jsonl.

set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
TIER="${1:-quality-next}"
PAIRS="${2:-5}"
DASH="${DASH:-http://127.0.0.1:8090}"
# shellcheck disable=SC1090
source "$HOME/.config/trashcan/env"
command -v jq >/dev/null || { echo "Missing jq" >&2; exit 1; }

systemctl is-active --quiet llama-server || { echo "llama-server is not running. Start it first." >&2; exit 1; }
was_sensord="$(systemctl is-active trashcan-sensord || true)"
was_dash="$(systemctl is-active trashcan-dash || true)"

echo "This test stops and starts trashcan-dash and trashcan-sensord with sudo."
sudo -v
# Keep the sudo ticket alive for the whole run, so it never stops at a password prompt.
( while true; do sudo -n true 2>/dev/null; sleep 50; done ) &
keepalive=$!
poller=""

restore() {
  [ -n "$poller" ] && kill "$poller" 2>/dev/null || true
  kill "$keepalive" 2>/dev/null || true
  for u in trashcan-sensord trashcan-dash; do
    want="$was_sensord"; [ "$u" = trashcan-dash ] && want="$was_dash"
    if [ "$want" = active ]; then sudo systemctl start "$u"; else sudo systemctl stop "$u"; fi
  done
  echo "Services restored: trashcan-sensord $(systemctl is-active trashcan-sensord || true), trashcan-dash $(systemctl is-active trashcan-dash || true)"
}
trap restore EXIT

monitoring() {
  if [ "$1" = on ]; then
    # Pairs alternate (off-on, on-off), so "on" can follow "on": keep one page stand-in only.
    [ -n "$poller" ] && return 0
    sudo systemctl start trashcan-sensord trashcan-dash
    sleep 8
    ( n=0; while true; do
        curl -s -o /dev/null "$DASH/api/now" || true
        if [ $(( n % 8 )) = 0 ]; then curl -s -o /dev/null "$DASH/api/history?minutes=60" || true; fi
        if [ $(( n % 30 )) = 0 ]; then curl -s -o /dev/null "$DASH/api/summary?days=7" || true; curl -s -o /dev/null "$DASH/api/bench" || true; fi
        n=$(( n + 1 )); sleep 2
      done ) &
    poller=$!
  else
    [ -n "$poller" ] && { kill "$poller" 2>/dev/null || true; wait "$poller" 2>/dev/null || true; poller=""; }
    sudo systemctl stop trashcan-dash trashcan-sensord
    sleep 3
  fi
}

para="The Mac Pro 6,1 uses a single shared thermal core cooled by one large fan. "
long=""; for _ in $(seq 1 280); do long+="$para"; done

# request <prompt> <max tokens> <jq field> -> prints the speed
request() {
  jq -n --arg m "$TIER" --arg q "run $(date +%s%N)
$1" --argjson mt "$2" '{model:$m, max_tokens:$mt, cache_prompt:false, messages:[{role:"user", content:$q}]}' \
    | curl -sS --max-time 900 "$TRASHCAN_HOST/v1/chat/completions" \
        -H "Authorization: Bearer $TRASHCAN_API_KEY" -H "Content-Type: application/json" -d @- \
    | jq -r ".timings.$3 // empty"
}
measure() {   # prints "read_tps write_tps"
  local r w
  r="$(request "Summarize in one sentence:

$long" 1 prompt_per_second)"
  w="$(request "Explain in about 250 words how a heat pipe moves heat away from a processor." 300 predicted_per_second)"
  [ -n "$r" ] && [ -n "$w" ] || { echo "No timings from the server; stopping." >&2; exit 1; }
  printf '%.2f %.2f\n' "$r" "$w"
}

echo "== Warm-up: loading $TIER and one untimed request"
request "Reply with the word ready." 8 predicted_per_second >/dev/null

results=()
for p in $(seq 1 "$PAIRS"); do
  if [ $(( p % 2 )) = 1 ]; then order=(off on); else order=(on off); fi
  declare -A got=()
  for c in "${order[@]}"; do
    echo "== Pair $p of $PAIRS: monitoring $c"
    monitoring "$c"
    got[$c]="$(measure)"
    echo "   read / write tok/s: ${got[$c]}"
  done
  results+=("$p ${order[0]}-${order[1]} ${got[off]} ${got[on]}")
  unset got
done
monitoring off   # stop the poller before restore() decides what to start

summary="$(printf '%s\n' "${results[@]}" | python3 -I -c '
import sys, statistics as st
rows = [l.split() for l in sys.stdin if l.strip()]
out = ["| Pair | Order | Read off | Read on | Read slowdown | Write off | Write on | Write slowdown |", "|---|---|---|---|---|---|---|---|"]
rs, ws, roff, woff = [], [], [], []
for p, order, r0, w0, r1, w1 in rows:
    r0, w0, r1, w1 = map(float, (r0, w0, r1, w1))
    rs.append(100 * (r0 - r1) / r0); ws.append(100 * (w0 - w1) / w0); roff.append(r0); woff.append(w0)
    out.append(f"| {p} | {order} | {r0:.1f} | {r1:.1f} | {rs[-1]:+.1f}% | {w0:.2f} | {w1:.2f} | {ws[-1]:+.1f}% |")
def verdict(name, d, off):
    noise = 100 * (max(off) - min(off)) / st.median(off)
    m = st.median(d)
    if noise > 2 and abs(m) < noise / 2:
        v = f"inconclusive: run-to-run spread of the off runs is {noise:.1f}%"
    else:
        v = ("under 1%" if m < 1 else "over 1%") + f" (spread of the off runs {noise:.1f}%)"
    return f"- {name}: median slowdown {m:+.1f}%, range {min(d):+.1f}% to {max(d):+.1f}%: {v}", m
lr, mr = verdict("Reading", rs, roff)
lw, mw = verdict("Writing", ws, woff)
print("\n".join(out)); print(); print(lr); print(lw)
print(f"#VALUES {mr:.2f} {mw:.2f} {len(rows)}")
')"

values="$(printf '%s\n' "$summary" | sed -n 's/^#VALUES //p')"
summary="$(printf '%s\n' "$summary" | grep -v '^#VALUES')"
{
  echo
  echo "### Monitoring overhead ($(date '+%Y-%m-%d %H:%M')), $TIER, $PAIRS pairs"
  echo
  echo "Off: trashcan-dash and trashcan-sensord stopped. On: both running plus a stand-in for one open page. Slowdown = (off - on) / off; positive means monitoring made it slower. Target: under 1%."
  echo
  printf '%s\n' "$summary"
} | tee -a "$REPO_DIR/docs/benchmarks.md"

read -r m_read m_write n <<< "$values"
python3 -I "$REPO_DIR/scripts/bench_record.py" overhead --tier "$TIER" --read "$m_read" --write "$m_write" --pairs "$n" || true
echo
echo "Results appended to docs/benchmarks.md and docs/benchmarks.jsonl"
