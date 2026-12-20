#!/usr/bin/env bash
# Notes pipeline with attribution check (docs/10-notes-pipeline.md):
#   A. clean the input so every line names its speaker  (scripts/notes/clean_input.py)
#   B. ask a model for notes with evidence quotes        (prompts/<mode>-evidence.txt)
#   C. check every quote against the cleaned input       (scripts/notes/check_attribution.py)
#
# Usage: ./scripts/notes-pipeline.sh <meeting|email> private/<input>.txt [tier ...]
#        default tiers: quality quality-next
# Inputs and outputs stay in private/ (git-ignored). Only a counts table goes to
# docs/benchmarks.md, with no text from the input or the notes.
#
# Options (environment variables):
#   MAX_TOKENS=N   answer budget, thinking included (default 10000 meeting, 8192 email)

set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck disable=SC1090
source "$HOME/.config/trashcan/env"
command -v jq >/dev/null || { echo "Missing jq" >&2; exit 1; }

mode="${1:-}"; input="${2:-}"
case "$mode" in
  meeting) prompt="$REPO_DIR/prompts/pmo-notes-evidence.txt";    MAX_TOKENS="${MAX_TOKENS:-10000}" ;;
  email)   prompt="$REPO_DIR/prompts/email-summary-evidence.txt"; MAX_TOKENS="${MAX_TOKENS:-8192}" ;;
  *) echo "Usage: $0 <meeting|email> private/<input>.txt [tier ...]" >&2; exit 1 ;;
esac
[ -f "$input" ] || { echo "Missing input file: $input" >&2; exit 1; }
case "$(realpath "$input")" in
  "$REPO_DIR"/private/*) ;;
  *) echo "Put the input in $REPO_DIR/private/ so it can never be committed." >&2; exit 1 ;;
esac
shift 2
tiers=("$@")
[ ${#tiers[@]} -eq 0 ] && tiers=(quality quality-next)

stamp="$(date '+%Y-%m-%d-%H%M')"
base="$(basename "$input" .txt)"
dir="$REPO_DIR/private/$base-$stamp"
mkdir -p "$dir"

# A. Clean
python3 -I "$REPO_DIR/scripts/notes/clean_input.py" "$mode" "$input" -o "$dir/cleaned.txt"

for i in $(seq 1 30); do
  code="$(curl -s -o /dev/null -w '%{http_code}' "$TRASHCAN_HOST/health" -H "Authorization: Bearer $TRASHCAN_API_KEY" || true)"
  [ "$code" = "200" ] && break
  [ "$i" = 1 ] && echo "Waiting for llama-server at $TRASHCAN_HOST ..."
  sleep 2
done
[ "$code" = "200" ] || { echo "llama-server is not answering at $TRASHCAN_HOST" >&2; exit 1; }

rows=""
for t in "${tiers[@]}"; do
  echo "== $t (may take several minutes; do not press Ctrl+C)"
  t0=$SECONDS
  # B. Notes with evidence
  resp="$(jq -n --arg m "$t" --rawfile p "$prompt" --rawfile x "$dir/cleaned.txt" --argjson mt "$MAX_TOKENS" \
      '{model:$m, max_tokens:$mt, messages:[{role:"user", content:($p + "\n\n--- TEXT START ---\n" + $x + "--- TEXT END ---")}]}' \
    | curl -sS --max-time 2400 "$TRASHCAN_HOST/v1/chat/completions" \
        -H "Authorization: Bearer $TRASHCAN_API_KEY" -H "Content-Type: application/json" -d @- || true)"
  wall=$(( SECONDS - t0 ))
  [ -n "$resp" ] || { echo "   No response. Is llama-server running? Stopping." >&2; exit 1; }
  printf '%s' "$resp" | jq -r '.choices[0].message.content // empty' > "$dir/$t-notes.md" 2>/dev/null || true
  gen="$(printf '%s' "$resp" | jq -r '.timings.predicted_n // "?"' 2>/dev/null || echo '?')"
  finish="$(printf '%s' "$resp" | jq -r '.choices[0].finish_reason // "?"' 2>/dev/null || echo '?')"
  [ -s "$dir/$t-notes.md" ] || printf '(no answer) %s\n' "$(printf '%s' "$resp" | head -c 300)" > "$dir/$t-notes.md"
  echo "   ${wall} s, ${gen} tokens${finish:+, finish: $finish}"
  [ "$finish" = "length" ] && echo "   WARNING: answer cut off at MAX_TOKENS ($MAX_TOKENS)"

  # C. Check
  python3 -I "$REPO_DIR/scripts/notes/check_attribution.py" "$dir/cleaned.txt" "$dir/$t-notes.md" \
    -o "$dir/$t-check.md" | sed -n '3,8p' || true
  c() { sed -n "s/^| $1 | \([0-9]*\) |$/\1/p" "$dir/$t-check.md" | head -1; }
  total="$(sed -n 's/^# Attribution check: \([0-9]*\) evidence quotes$/\1/p' "$dir/$t-check.md")"
  rows+="| $mode | $t | $wall | $gen | ${total:-0} | $(c OK) | $(c 'WRONG SPEAKER') | $(c 'NOT FOUND') | $(c 'TOO SHORT') |"$'\n'
done

{
  echo
  echo "### Notes pipeline with attribution check ($(date '+%Y-%m-%d %H:%M')): input and notes kept private"
  echo
  echo "| Mode | Tier | Seconds | Tokens written | Quotes | OK | Wrong speaker | Not found | Too short |"
  echo "|---|---|---|---|---|---|---|---|---|"
  printf '%s' "$rows"
} | tee -a "$REPO_DIR/docs/benchmarks.md"

echo
echo "Private results: ${dir#$REPO_DIR/}/  (cleaned.txt, <tier>-notes.md, <tier>-check.md)"
