#!/usr/bin/env bash
# Correctness check for split mode and flash attention (docs/09-update-2026-12.md).
#
# A setting can be faster but compute wrong results on an old GPU. This script
# measures perplexity (how well the model predicts a fixed text) with:
#   1. layer split, flash attention off   (the setup we have used so far)
#   2. layer split, flash attention on
#   3. tensor split, flash attention on   (tensor split requires it)
# Same model, same text, same settings otherwise. If a setting computes
# correctly, its score lands within about 1% of the baseline. A broken setting
# gives a clearly different score, or nan.
#
# Usage: ./scripts/ppl-check.sh <fast|code|quality|try-qwen4|try-gemma|try-maple>
# Stop llama-server first (it holds VRAM).
#
# Options (environment variables):
#   CHUNKS=12     512-token chunks to score (more = slower, steadier)
#   CONFIGS="layer:0 layer:1 tensor:1"   which split:fa pairs to run

set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$REPO_DIR/docs/benchmarks.md"
MODELS=/srv/llm/models
PPL_BIN="${PPL_BIN:-$HOME/src/llama.cpp/build/bin/llama-perplexity}"
CHUNKS="${CHUNKS:-12}"
CONFIGS="${CONFIGS:-layer:0 layer:1 tensor:1}"
PINNED="$(head -1 "$REPO_DIR/config/llama/PINNED" 2>/dev/null || echo unknown)"

tier="${1:-}"
case "$tier" in
  fast|code|try-maple)            threads=2;  extra=() ;;
  quality|try-qwen4|try-gemma)    threads=12; extra=(-ncmoe 99) ;;
  *) echo "Usage: $0 <fast|code|quality|try-qwen4|try-gemma|try-maple>" >&2; exit 1 ;;
esac

[ -x "$PPL_BIN" ] || {
  echo "Missing $PPL_BIN. Build it (same source, about 2 minutes):" >&2
  echo "  cmake --build ~/src/llama.cpp/build --config Release -j 24 --target llama-perplexity" >&2
  exit 1; }
[ -e "$MODELS/$tier.gguf" ] || { echo "Missing $MODELS/$tier.gguf" >&2; exit 1; }
if systemctl is-active --quiet llama-server 2>/dev/null; then
  echo "llama-server is running and holds VRAM. Stop it first: sudo systemctl stop llama-server" >&2
  exit 1
fi

# Test text: this repo's own docs. Fixed, plain English, and on every machine
# that has the repo. Same text for every run, so scores are comparable.
text="$(mktemp --suffix=.txt)"
trap 'rm -f "$text"' EXIT
cat "$REPO_DIR"/README.md "$REPO_DIR"/docs/0*.md > "$text"

declare -A ppl secs
base=""
for cfg in $CONFIGS; do
  sm="${cfg%%:*}"; fa="${cfg##*:}"
  echo "== $tier: split $sm, flash attention $fa ($CHUNKS chunks; about 1 to 3 minutes)"
  t0=$SECONDS
  log="$("$PPL_BIN" -m "$(readlink -f "$MODELS/$tier.gguf")" -f "$text" -c 512 --chunks "$CHUNKS" \
          -ngl 99 -sm "$sm" -fa "$( [ "$fa" = 1 ] && echo on || echo off )" \
          -t "$threads" "${extra[@]}" 2>&1)" || {
    echo "   FAILED. Last lines:"; printf '%s\n' "$log" | tail -8
    ppl[$cfg]="failed"; secs[$cfg]=$(( SECONDS - t0 )); continue; }
  value="$(printf '%s\n' "$log" | sed -n 's/.*Final estimate: PPL = \([0-9.na]*\).*/\1/p' | tail -1)"
  ppl[$cfg]="${value:-none}"
  secs[$cfg]=$(( SECONDS - t0 ))
  echo "   PPL = ${ppl[$cfg]}   (${secs[$cfg]} s)"
  [ -z "$base" ] && base="${ppl[$cfg]}"
done

{
  echo
  echo "### Perplexity check $tier: $(date '+%Y-%m-%d %H:%M'), llama.cpp $PINNED"
  echo
  echo "Text: README.md + docs/0*.md, $CHUNKS chunks of 512 tokens, threads $threads ${extra[*]:-}"
  echo
  echo "| Split | Flash attention | PPL | Diff vs first row | Time (s) | Verdict |"
  echo "|---|---|---|---|---|---|"
} | tee -a "$OUT"

for cfg in $CONFIGS; do
  sm="${cfg%%:*}"; fa="${cfg##*:}"; v="${ppl[$cfg]}"
  if [[ "$v" =~ ^[0-9.]+$ ]] && [[ "$base" =~ ^[0-9.]+$ ]]; then
    read -r diff verdict < <(awk -v v="$v" -v b="$base" 'BEGIN{d=(v-b)/b*100; a=d<0?-d:d;
      printf "%+.2f%% %s\n", d, (a<=1.0?"OK":(a<=3.0?"CHECK":"WRONG"))}')
  else
    diff="n/a"; verdict="WRONG"
  fi
  echo "| $sm | $fa | $v | $diff | ${secs[$cfg]} | $verdict |" | tee -a "$OUT"
done

echo
echo "OK = same result as the baseline. CHECK = small drift, tell Claude. WRONG = do not use."
echo "Results appended to docs/benchmarks.md"
