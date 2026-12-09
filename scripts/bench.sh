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
  local para="The Mac Pro 6,1 uses a single shared thermal core cooled by one large fan. "
  local text=""
  for _ in $(seq 1 280); do text+="$para"; done   # roughly 4,000 tokens
  header "Time to first token" "~4k-token prompt, non-streaming, via $TRASHCAN_HOST"
  echo "| Tier | Prompt tokens | Prompt time (s) | Prompt tok/s | Gen tok/s |" >> "$OUT"
  echo "|---|---|---|---|---|" >> "$OUT"
  for tier in code quality; do
    echo "== TTFT: $tier (first call may include model load time; run twice if so)"
    jq -n --arg m "$tier" --arg t "$text" \
      '{model:$m, max_tokens:64, messages:[{role:"user", content:("Summarize in one sentence:\n\n" + $t)}]}' \
    | curl -s "$TRASHCAN_HOST/v1/chat/completions" \
        -H "Authorization: Bearer $TRASHCAN_API_KEY" -H "Content-Type: application/json" -d @- \
    | jq -r --arg m "$tier" '.timings | "| \($m) | \(.prompt_n) | \((.prompt_ms/1000*10|floor)/10) | \(.prompt_per_second|floor) | \(.predicted_per_second*10|floor/10) |"' \
    | tee -a "$OUT"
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
