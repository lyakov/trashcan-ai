#!/usr/bin/env bash
# Notes pipeline with attribution check (docs/10-notes-pipeline.md).
#
# email:   A. clean  ->  B. summary with evidence quotes  ->  C. check every quote
# meeting: A. clean  ->  split into parts of about 1,100 words
#          -> B1. extract decisions, actions, risks and questions per part, each with a quote
#          -> C1. check every quote, mark each item VERIFIED / NEEDS REVIEW / NO EVIDENCE
#          -> B2. write the 10-section notes from the checked items only (no transcript)
#          -> C2. check the quotes in the final notes again
#
# Usage: ./scripts/notes-pipeline.sh <meeting|email> private/<input>.txt [tier ...]
#        default tiers: quality-next
# Inputs and outputs stay in private/ (git-ignored). Only a counts table goes to
# docs/benchmarks.md, with no text from the input or the notes.
#
# Options (environment variables):
#   MAX_TOKENS=N   answer budget per call, thinking included
#                  (default: email 8192, meeting extract 6000, meeting compose 10000)
#   PART_WORDS=N   words per meeting part (default 1100)
#   THINK_EXTRACT=N  thinking cap per meeting part (default 1500 tokens)
#   THINK_COMPOSE=N  thinking cap for the final meeting notes (default 2500 tokens)
#   THINK_EMAIL=N    thinking cap for email (default -1 = no cap)
# When a cap is reached the server ends the thinking and the model writes its
# answer. Without caps, thinking used the whole budget on meeting parts.

set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
N="$REPO_DIR/scripts/notes"
# shellcheck disable=SC1090
source "$HOME/.config/trashcan/env"
command -v jq >/dev/null || { echo "Missing jq" >&2; exit 1; }

mode="${1:-}"; input="${2:-}"
case "$mode" in meeting|email) ;; *) echo "Usage: $0 <meeting|email> private/<input>.txt [tier ...]" >&2; exit 1 ;; esac
[ -f "$input" ] || { echo "Missing input file: $input" >&2; exit 1; }
case "$(realpath "$input")" in
  "$REPO_DIR"/private/*) ;;
  *) echo "Put the input in $REPO_DIR/private/ so it can never be committed." >&2; exit 1 ;;
esac
shift 2
tiers=("$@")
[ ${#tiers[@]} -eq 0 ] && tiers=(quality-next)

stamp="$(date '+%Y-%m-%d-%H%M')"
dir="$REPO_DIR/private/$(basename "$input" .txt)-$stamp"
mkdir -p "$dir"

for i in $(seq 1 30); do
  code="$(curl -s -o /dev/null -w '%{http_code}' "$TRASHCAN_HOST/health" -H "Authorization: Bearer $TRASHCAN_API_KEY" || true)"
  [ "$code" = "200" ] && break
  [ "$i" = 1 ] && echo "Waiting for llama-server at $TRASHCAN_HOST ..."
  sleep 2
done
[ "$code" = "200" ] || { echo "llama-server is not answering at $TRASHCAN_HOST" >&2; exit 1; }

# call_model <tier> <prompt file> <text file> <max tokens> <output file> <thinking cap or -1>
# Prints "<tokens written> <finish reason>" and writes the answer to the output file.
call_model() {
  local resp
  resp="$(jq -n --arg m "$1" --rawfile p "$2" --rawfile x "$3" --argjson mt "$4" --argjson rb "${6:--1}" \
      '{model:$m, max_tokens:$mt, reasoning_budget_tokens:$rb, messages:[{role:"user", content:($p + "\n\n--- TEXT START ---\n" + $x + "--- TEXT END ---")}]}' \
    | curl -sS --max-time 2400 "$TRASHCAN_HOST/v1/chat/completions" \
        -H "Authorization: Bearer $TRASHCAN_API_KEY" -H "Content-Type: application/json" -d @- || true)"
  [ -n "$resp" ] || { echo "   No response. Is llama-server running? Stopping." >&2; exit 1; }
  printf '%s' "$resp" | jq -r '.choices[0].message.content // empty' > "$5" 2>/dev/null || true
  [ -s "$5" ] || printf '(no answer) %s\n' "$(printf '%s' "$resp" | head -c 300)" > "$5"
  printf '%s' "$resp" | jq -r '"\(.timings.predicted_n // 0) \(.choices[0].finish_reason // "?")"' 2>/dev/null || echo "0 ?"
}

count() { sed -n "s/^| $2 | \([0-9]*\) |$/\1/p" "$1" | head -1; }

# A. Clean
python3 -I "$N/clean_input.py" "$mode" "$input" -o "$dir/cleaned.txt"

rows=""
stages=""   # per-stage timing rows (numbers only), Phase 11.1
if [ "$mode" = email ]; then
  for t in "${tiers[@]}"; do
    echo "== $t (may take several minutes; do not press Ctrl+C)"
    t0=$SECONDS
    read -r gen finish < <(call_model "$t" "$REPO_DIR/prompts/email-summary-evidence.txt" "$dir/cleaned.txt" "${MAX_TOKENS:-8192}" "$dir/$t-notes.md" "${THINK_EMAIL:--1}")
    wall=$(( SECONDS - t0 ))
    echo "   ${wall} s, ${gen} tokens, finish: $finish"
    [ "$finish" = "length" ] && echo "   WARNING: answer cut off at the token limit"
    python3 -I "$N/check_attribution.py" "$dir/cleaned.txt" "$dir/$t-notes.md" -o "$dir/$t-check.md" | sed -n '3,8p' || true
    c="$dir/$t-check.md"
    total="$(sed -n 's/^# Attribution check: \([0-9]*\) evidence quotes$/\1/p' "$c")"
    rows+="| email | $t | $wall | $gen | - | - | - | ${total:-0} | $(count "$c" OK) | $(count "$c" 'WRONG SPEAKER') | $(count "$c" 'NOT FOUND') |"$'\n'
  done
else
  parts="$(python3 -I "$N/meeting_steps.py" split "$dir/cleaned.txt" "$dir/parts" --words "${PART_WORDS:-1100}")"
  python3 -I "$N/meeting_steps.py" facts "$dir/cleaned.txt" > "$dir/facts.txt"
  echo "Transcript split into $parts parts."
  for t in "${tiers[@]}"; do
    t0=$SECONDS; gen_total=0
    mkdir -p "$dir/$t"
    # B1. Extract per part
    for p in "$dir"/parts/part-*.txt; do
      name="$(basename "$p" .txt)"
      echo "== $t: extract $name (a few minutes; do not press Ctrl+C)"
      s0=$SECONDS
      read -r gen finish < <(call_model "$t" "$REPO_DIR/prompts/meeting-extract.txt" "$p" "${MAX_TOKENS:-6000}" "$dir/$t/$name-items.md" "${THINK_EXTRACT:-1500}")
      gen_total=$(( gen_total + gen ))
      echo "   ${gen} tokens, $(( SECONDS - s0 )) s, finish: $finish"
      stages+="| $t | extract $name | $(( SECONDS - s0 )) | $gen | $finish |"$'\n'
      [ "$finish" = "length" ] && echo "   WARNING: $name cut off at the token limit; some items may be missing"
    done
    # C1. Check and mark items
    n_items="$(python3 -I "$N/meeting_steps.py" collect "$dir/$t"/part-*-items.md -o "$dir/$t/items.md")"
    python3 -I "$N/check_attribution.py" "$dir/cleaned.txt" "$dir/$t/items.md" -o "$dir/$t/items-check.md" --json "$dir/$t/items-check.json" >/dev/null || true
    marks="$(python3 -I "$N/meeting_steps.py" annotate "$dir/$t/items.md" "$dir/$t/items-check.json" -o "$dir/$t/items-checked.md")"
    echo "   $n_items items: $marks"
    verified="$(sed -n 's/.*VERIFIED=\([0-9]*\).*/\1/p' <<<"$marks")"
    review="$(sed -n 's/.*NEEDS REVIEW=\([0-9]*\).*/\1/p' <<<"$marks")"
    noev="$(sed -n 's/.*NO EVIDENCE=\([0-9]*\).*/\1/p' <<<"$marks")"
    # B2. Compose from checked items only
    { cat "$dir/facts.txt"; echo; echo "Items:"; cat "$dir/$t/items-checked.md"; } > "$dir/$t/compose-input.txt"
    echo "== $t: write notes from checked items (several minutes; do not press Ctrl+C)"
    s0=$SECONDS
    read -r gen finish < <(call_model "$t" "$REPO_DIR/prompts/meeting-compose.txt" "$dir/$t/compose-input.txt" "${MAX_TOKENS:-10000}" "$dir/$t/notes.md" "${THINK_COMPOSE:-2500}")
    gen_total=$(( gen_total + gen ))
    echo "   ${gen} tokens, $(( SECONDS - s0 )) s, finish: $finish"
    stages+="| $t | write notes | $(( SECONDS - s0 )) | $gen | $finish |"$'\n'
    [ "$finish" = "length" ] && echo "   WARNING: notes cut off at the token limit"
    # C2. Check the final notes
    python3 -I "$N/check_attribution.py" "$dir/cleaned.txt" "$dir/$t/notes.md" -o "$dir/$t/notes-check.md" | sed -n '3,8p' || true
    wall=$(( SECONDS - t0 ))
    c="$dir/$t/notes-check.md"
    total="$(sed -n 's/^# Attribution check: \([0-9]*\) evidence quotes$/\1/p' "$c")"
    echo "   total ${wall} s"
    rows+="| meeting | $t | $wall | $gen_total | ${n_items:-0} | ${verified:-0} | $(( ${review:-0} + ${noev:-0} )) | ${total:-0} | $(count "$c" OK) | $(count "$c" 'WRONG SPEAKER') | $(count "$c" 'NOT FOUND') |"$'\n'
  done
fi

{
  echo
  echo "### Notes pipeline with attribution check ($(date '+%Y-%m-%d %H:%M')): input and notes kept private"
  echo
  echo "| Mode | Tier | Seconds | Tokens written | Items extracted | Items verified | Items needing review | Quotes in final text | OK | Wrong speaker | Not found |"
  echo "|---|---|---|---|---|---|---|---|---|---|---|"
  printf '%s' "$rows"
  if [ -n "$stages" ]; then
    echo
    echo "Stage timings (model calls only; cleaning, splitting and checks take under a second):"
    echo
    echo "| Tier | Stage | Seconds | Tokens written | Finish |"
    echo "|---|---|---|---|---|"
    printf '%s' "$stages"
  fi
} | tee -a "$REPO_DIR/docs/benchmarks.md"

echo
echo "Private results: ${dir#$REPO_DIR/}/"
echo "${dir#$REPO_DIR/}" > "$REPO_DIR/private/LAST_RUN"
[ "$mode" = meeting ] && echo "  Read <tier>/notes.md (section 11 lists items to review) and <tier>/notes-check.md."
echo "  The folder name is also in private/LAST_RUN."
exit 0
