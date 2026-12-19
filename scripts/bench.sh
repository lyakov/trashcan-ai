#!/usr/bin/env bash
# Benchmarks for TrashCan AI. See docs/07-benchmarks.md.
#
# Usage:
#   ./scripts/bench.sh all | fast | code | quality   # llama-bench (stop llama-server first)
#   ./scripts/bench.sh ttft                          # time to first token via the running server
#
# Options (environment variables):
#   FA=1          flash attention on (default off)
#   NCMOE=N       expert layers kept on CPU for the quality tier (default 99 = all)
#   THREADS=N     override thread count
#   REPS=N        repetitions (default 3)

set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$REPO_DIR/docs/benchmarks.md"
BENCH=/opt/llama.cpp/bin/llama-bench
MODELS=/srv/llm/models
FA="${FA:-0}"
NCMOE="${NCMOE:-99}"
REPS="${REPS:-3}"
PINNED="$(head -1 "$REPO_DIR/config/llama/PINNED" 2>/dev/null || echo unknown)"

header() {
  {
    echo
    echo "### $1: $(date '+%Y-%m-%d %H:%M'), llama.cpp $PINNED, kernel $(uname -r)"
    echo
    echo "Settings: $2"
    echo
  } >> "$OUT"
}

run_bench() {
  local tier="$1" threads extra=()
  [ -e "$MODELS/$tier.gguf" ] || { echo "Missing $MODELS/$tier.gguf" >&2; return 1; }
  if [ "$tier" = "quality" ]; then
    threads="${THREADS:-12}"
    extra=(-ncmoe "$NCMOE")
  else
    threads="${THREADS:-2}"
  fi
  if systemctl is-active --quiet llama-server 2>/dev/null; then
    echo "llama-server is running and holds VRAM. Stop it first: sudo systemctl stop llama-server" >&2
    exit 1
  fi
  echo "== llama-bench: $tier (threads $threads, fa $FA ${extra[*]:-})"
  header "llama-bench $tier" "ngl 99, split layer, threads $threads, fa $FA ${extra[*]:-}"
  "$BENCH" -m "$MODELS/$tier.gguf" -ngl 99 -sm layer -t "$threads" -fa "$FA" \
    -p 512 -n 128 -r "$REPS" "${extra[@]}" -o md | tee -a "$OUT"
}

run_ttft() {
  # shellcheck disable=SC1090
  source "$HOME/.config/trashcan/env"
  command -v jq >/dev/null || { echo "Missing jq" >&2; exit 1; }

  # Wait up to 60 s for the server to accept requests (it may have just started).
  local i code
  for i in $(seq 1 30); do
    code="$(curl -s -o /dev/null -w '%{http_code}' "$TRASHCAN_HOST/health" -H "Authorization: Bearer $TRASHCAN_API_KEY" || true)"
    [ "$code" = "200" ] && break
    [ "$i" = 1 ] && echo "Waiting for llama-server at $TRASHCAN_HOST ..."
    sleep 2
  done
  if [ "$code" != "200" ]; then
    echo "llama-server is not answering at $TRASHCAN_HOST (last HTTP code: ${code:-none})." >&2
    echo "Check: systemctl status llama-server; journalctl -u llama-server -n 40" >&2
    exit 1
  fi

  local para="The Mac Pro 6,1 uses a single shared thermal core cooled by one large fan. "
  local text="" resp row
  for _ in $(seq 1 280); do text+="$para"; done   # roughly 4,000 tokens
  header "Time to first token" "~4k-token prompt, non-streaming, via $TRASHCAN_HOST"
  echo "| Tier | Prompt tokens | Prompt time (s) | Prompt tok/s | Gen tok/s |" >> "$OUT"
  echo "|---|---|---|---|---|" >> "$OUT"
  for tier in code quality; do
    case "$tier" in
      code)    echo "== TTFT: $tier (about 30 s; longer if the model has to load)" ;;
      quality) echo "== TTFT: $tier (up to 3 min if it has to load 21 GB, about 45 s if loaded). Please wait, do not press Ctrl+C" ;;
    esac
    local t0=$SECONDS
    # cache_prompt:false and a unique first line make the server read the whole
    # prompt every time, so repeated runs measure the same work.
    resp="$(jq -n --arg m "$tier" --arg t "$text" --arg n "run $(date +%s%N)" \
      '{model:$m, max_tokens:64, cache_prompt:false, messages:[{role:"user", content:($n + "\nSummarize in one sentence:\n\n" + $t)}]}' \
      | curl -sS --max-time 900 "$TRASHCAN_HOST/v1/chat/completions" \
          -H "Authorization: Bearer $TRASHCAN_API_KEY" -H "Content-Type: application/json" -d @- || true)"
    if ! row="$(printf '%s' "$resp" | jq -er --arg m "$tier" \
        '(.timings // error("no timings")) | "| \($m) | \(.prompt_n) | \((.prompt_ms/1000*10|floor)/10) | \(.prompt_per_second|floor) | \(.predicted_per_second*10|floor/10) |"' 2>/dev/null)"; then
      echo "   No timings in the response for $tier. Server said:" >&2
      printf '%s\n' "${resp:-<empty response>}" | head -c 600 >&2; echo >&2
      continue
    fi
    echo "$row" | tee -a "$OUT"
    echo "   (wall time including any model load: $(( SECONDS - t0 )) s)"
  done
}

case "${1:-}" in
  all)                 for t in fast code quality; do run_bench "$t"; done ;;
  fast|code|quality)   run_bench "$1" ;;
  ttft)                run_ttft ;;
  *) echo "Usage: $0 all|fast|code|quality|ttft" >&2; exit 1 ;;
esac

echo
echo "Results appended to docs/benchmarks.md"
