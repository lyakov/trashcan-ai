#!/usr/bin/env bash
# Benchmarks for TrashCan AI. See docs/07-benchmarks.md.
#
# Usage:
#   ./scripts/bench.sh all | fast | code | quality   # llama-bench (stop llama-server first)
#   ./scripts/bench.sh quality-next                  # Qwen4 trial tier (D15)
#   ./scripts/bench.sh ttft [tier ...]               # time to first token via the running server
#   ./scripts/bench.sh write [tier ...]              # writing speed, short and long, with MTP stats
#                                                    # (default tiers: code quality)
#
# Options (environment variables):
#   SM=layer      split mode: layer (default) or tensor. Tensor needs FA=1.
#   FA=0          flash attention: 0 (default), 1, or 0,1 to run both
#   NCMOE=N       expert layers kept on CPU for MoE tiers (default 99 = all)
#   NGL=N         layers on the GPUs (default 99; 0 = CPU only)
#   THREADS=N     override thread count; a comma list tests several (THREADS=8,10,12)
#   BATCH=N       llama-bench -b (logical batch); comma list allowed
#   UBATCH=N      llama-bench -ub (micro-batch); comma list allowed
#   PROMPT=512    prompt tokens for the reading test (0 = skip reading)
#   GEN=128       tokens for the writing test (0 = skip writing)
#   REPS=N        repetitions (default 3)

set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$REPO_DIR/docs/benchmarks.md"
# Each result is also saved as data in docs/benchmarks.jsonl (Phase 12.2), for the dashboard's comparison.
RECORD=(python3 -I "$REPO_DIR/scripts/bench_record.py")
BENCH=/opt/llama.cpp/bin/llama-bench
MODELS=/srv/llm/models
FA="${FA:-0}"
SM="${SM:-layer}"
NGL="${NGL:-99}"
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
  case "$tier" in
    quality|quality-next)   # MoE: experts in RAM, CPU does real work
      threads="${THREADS:-12}"
      [ "$NGL" != 0 ] && extra=(-ncmoe "$NCMOE") ;;
    *)
      threads="${THREADS:-2}" ;;
  esac
  [ "$NGL" = 0 ] && threads="${THREADS:-12}"
  case "$SM" in layer|tensor) ;; *) echo "SM must be layer or tensor" >&2; exit 1 ;; esac
  if [ "$SM" = tensor ] && [ "$FA" != 1 ]; then
    echo "Tensor split needs flash attention: use SM=tensor FA=1" >&2; exit 1
  fi
  if systemctl is-active --quiet llama-server 2>/dev/null; then
    echo "llama-server is running and holds VRAM. Stop it first: sudo systemctl stop llama-server" >&2
    exit 1
  fi
  [ -n "${BATCH:-}" ] && extra+=(-b "$BATCH")
  [ -n "${UBATCH:-}" ] && extra+=(-ub "$UBATCH")
  echo "== llama-bench: $tier (ngl $NGL, split $SM, threads $threads, fa $FA ${extra[*]:-})"
  local settings="ngl $NGL, split $SM, threads $threads, fa $FA, p ${PROMPT:-512}, n ${GEN:-128} ${extra[*]:-}"
  header "llama-bench $tier" "$settings"
  local table
  table="$("$BENCH" -m "$(readlink -f "$MODELS/$tier.gguf")" -ngl "$NGL" -sm "$SM" -t "$threads" -fa "$FA" \
    -p "${PROMPT:-512}" -n "${GEN:-128}" -r "$REPS" "${extra[@]}" -o md | tee -a "$OUT")"
  printf '%s\n' "$table"
  printf '%s\n' "$table" | "${RECORD[@]}" llama-bench --tier "$tier" --settings "$settings" || true
}

run_ttft() {
  local tiers=("$@")
  [ ${#tiers[@]} -eq 0 ] && tiers=(code quality)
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
  for tier in "${tiers[@]}"; do
    case "$tier" in
      quality*) echo "== TTFT: $tier (up to 3 min if a large model has to load, about 60 s if loaded). Please wait, do not press Ctrl+C" ;;
      *)        echo "== TTFT: $tier (about 30 s; longer if the model has to load)" ;;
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
    printf '%s' "$resp" | "${RECORD[@]}" server --kind ttft --tier "$tier" || true
    echo "   (wall time including any model load: $(( SECONDS - t0 )) s)"
  done
}

# Writing speed, short and long context, with speculative decoding stats (MTP).
# Usage: ./scripts/bench.sh write [tier ...]   (default: quality-next quality-next-mtp)
run_write() {
  local tiers=("$@")
  [ ${#tiers[@]} -eq 0 ] && tiers=(quality-next quality-next-mtp)
  # shellcheck disable=SC1090
  source "$HOME/.config/trashcan/env"
  command -v jq >/dev/null || { echo "Missing jq" >&2; exit 1; }
  local i code
  for i in $(seq 1 30); do
    code="$(curl -s -o /dev/null -w '%{http_code}' "$TRASHCAN_HOST/health" -H "Authorization: Bearer $TRASHCAN_API_KEY" || true)"
    [ "$code" = "200" ] && break
    [ "$i" = 1 ] && echo "Waiting for llama-server at $TRASHCAN_HOST ..."
    sleep 2
  done
  [ "$code" = "200" ] || { echo "llama-server is not answering at $TRASHCAN_HOST" >&2; exit 1; }

  local para="The Mac Pro 6,1 uses a single shared thermal core cooled by one large fan. "
  local long="" resp row tier kind q
  for _ in $(seq 1 280); do long+="$para"; done   # roughly 4,000 tokens
  header "Writing speed" "short prompt and ~4k-token prompt, up to 700 tokens written, via $TRASHCAN_HOST"
  echo "| Tier | Context | Tokens written | Writing tok/s | Drafted | Accepted | Acceptance |" >> "$OUT"
  echo "|---|---|---|---|---|---|---|" >> "$OUT"
  for tier in "${tiers[@]}"; do
    for kind in short long; do
      if [ "$kind" = short ]; then
        q="Explain in about 400 words how a heat pipe moves heat away from a processor."
      else
        q="Read the text below, then explain in about 400 words what it says about cooling.

$long"
      fi
      echo "== write: $tier, $kind prompt (1 to 3 minutes; longer if the model has to load)"
      resp="$(jq -n --arg m "$tier" --arg q "run $(date +%s%N)
$q" '{model:$m, max_tokens:700, cache_prompt:false, messages:[{role:"user", content:$q}]}' \
        | curl -sS --max-time 1200 "$TRASHCAN_HOST/v1/chat/completions" \
            -H "Authorization: Bearer $TRASHCAN_API_KEY" -H "Content-Type: application/json" -d @- || true)"
      if ! row="$(printf '%s' "$resp" | jq -er --arg m "$tier" --arg k "$kind" \
          '(.timings // error("no timings")) | "| \($m) | \($k) | \(.predicted_n) | \(.predicted_per_second*10|floor/10) | \(.draft_n // 0) | \(.draft_n_accepted // 0) | \(if (.draft_n // 0) > 0 then ((.draft_n_accepted/.draft_n*100)|floor|tostring) + "%" else "-" end) |"' 2>/dev/null)"; then
        echo "   No timings for $tier. Server said:" >&2
        printf '%s\n' "${resp:-<empty response>}" | head -c 600 >&2; echo >&2
        continue
      fi
      echo "$row" | tee -a "$OUT"
      printf '%s' "$resp" | "${RECORD[@]}" server --kind write --tier "$tier" --context "$kind" || true
    done
  done
}

case "${1:-}" in
  all)                 for t in fast code quality; do run_bench "$t"; done ;;
  fast|code|quality|quality-next) run_bench "$1" ;;
  ttft)                shift; run_ttft "$@" ;;
  write)               shift; run_write "$@" ;;
  *) echo "Usage: $0 all|fast|code|quality|quality-next|ttft [tier ...]|write [tier ...]" >&2; exit 1 ;;
esac

echo
echo "Results appended to docs/benchmarks.md and docs/benchmarks.jsonl"
