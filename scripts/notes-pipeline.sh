#!/usr/bin/env bash
# Notes pipeline with attribution check (docs/10-notes-pipeline.md).
#
# email:   A. clean  ->  B. summary with evidence quotes  ->  C. check every quote
# meeting: A. clean  ->  split into parts of about 1,100 words
#          (every transcript line gets an ID: L001 ...)
#          -> B1. extract decisions, actions, risks, issues and questions per part,
#                 each with a line ID and a 4 to 8 word phrase from that line
#          -> C1. a script checks each phrase is in the cited line and takes the
#                 speaker and time from that line: VERIFIED / NEEDS REVIEW / NO EVIDENCE
#          -> B2. the model writes only the narrative sections from verified items
#          -> the script builds all tables and the 10-section notes plus section 11
#          -> C2. check the evidence tags in the final notes again
#
# Usage: ./scripts/notes-pipeline.sh <meeting|email> private/<input>.txt [tier ...]
#        default tiers: quality-next
# Inputs and outputs stay in private/ (git-ignored). Only a counts table goes to
# docs/benchmarks.md, with no text from the input or the notes.
#
# Options (environment variables):
#   MAX_TOKENS=N   answer budget per call, thinking included
#                  (default: email 8192, meeting extract 6000, meeting narrative 6000)
#   PART_WORDS=N   words per meeting part (default 1100)
#   THINK_EXTRACT=N  thinking cap per meeting part (default 800 tokens, Phase 11.4)
#   THINK_COMPOSE=N  thinking cap for the narrative sections (default 1000 tokens, Phase 11.4)
#   THINK_EMAIL=N    thinking cap for email (default -1 = no cap)
#   CACHE_PROMPT=0   read every prompt fresh. The server keeps recent prompts in
#                    RAM, so a second run on the same meeting reads its parts almost
#                    for free. Use 0 for timing tests; normal use keeps the default 1.
#   RUN_GROUP=name   label a set of runs (for example repeat-1221) so
#                    "bench_record.py stats --group name" can report median and range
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
CACHE_PROMPT="${CACHE_PROMPT:-1}"
case "$CACHE_PROMPT" in 0|1) ;; *) echo "CACHE_PROMPT must be 0 or 1" >&2; exit 1 ;; esac
# Run record (no names, paths or text): a run ID, and a short fingerprint of the
# input so runs on the same meeting can be grouped without saying which meeting.
run_id="$(date '+%Y%m%d-%H%M%S')-$(head -c 2 /dev/urandom | od -An -tx1 | tr -d ' \n')"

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
      --argjson cp "$([ "$CACHE_PROMPT" = 1 ] && echo true || echo false)" \
      '{model:$m, max_tokens:$mt, reasoning_budget_tokens:$rb, cache_prompt:$cp, messages:[{role:"user", content:($p + "\n\n--- TEXT START ---\n" + $x + "--- TEXT END ---")}]}' \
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
input_id="$(sha256sum "$dir/cleaned.txt" | cut -c1-10)"
input_words="$(wc -w < "$dir/cleaned.txt")"
echo "Run $run_id, input $input_id ($input_words words), prompt cache: $([ "$CACHE_PROMPT" = 1 ] && echo on || echo off)"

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
    t0=$SECONDS; gen_total=0; truncated=0
    mkdir -p "$dir/$t"
    # B1. Extract per part
    for p in "$dir"/parts/part-*.txt; do
      name="$(basename "$p" .txt)"
      echo "== $t: extract $name (a few minutes; do not press Ctrl+C)"
      s0=$SECONDS
      read -r gen finish < <(call_model "$t" "$REPO_DIR/prompts/meeting-extract.txt" "$p" "${MAX_TOKENS:-6000}" "$dir/$t/$name-items.md" "${THINK_EXTRACT:-800}")
      gen_total=$(( gen_total + gen ))
      echo "   ${gen} tokens, $(( SECONDS - s0 )) s, finish: $finish"
      stages+="| $t | extract $name | $(( SECONDS - s0 )) | $gen | $finish |"$'\n'
      [ "$finish" = "length" ] && { echo "   WARNING: $name cut off at the token limit; some items may be missing"; truncated=$(( truncated + 1 )); }
    done
    extract_secs=$(( SECONDS - t0 ))
    # C1. Check every item: the phrase must be in the cited line (Phase 11.4)
    read -r n_items verified review noev merged corrected < <(python3 -I "$N/meeting_steps.py" collect "$dir/cleaned.txt" "$dir/$t"/part-*-items.md -o "$dir/$t/items.json")
    echo "   $n_items items: VERIFIED=$verified NEEDS REVIEW=$review NO EVIDENCE=$noev (exact duplicates dropped: $merged, line IDs corrected: $corrected)"
    # B2. Narrative sections from verified items only; the script builds the tables
    python3 -I "$N/meeting_steps.py" narrative-input "$dir/facts.txt" "$dir/$t/items.json" -o "$dir/$t/narrative-input.txt"
    echo "== $t: write narrative sections (a few minutes; do not press Ctrl+C)"
    s0=$SECONDS
    read -r gen finish < <(call_model "$t" "$REPO_DIR/prompts/meeting-compose.txt" "$dir/$t/narrative-input.txt" "${MAX_TOKENS:-6000}" "$dir/$t/narrative.md" "${THINK_COMPOSE:-1000}")
    gen_total=$(( gen_total + gen ))
    narrative_secs=$(( SECONDS - s0 ))
    echo "   ${gen} tokens, ${narrative_secs} s, finish: $finish"
    stages+="| $t | write narrative | ${narrative_secs} | $gen | $finish |"$'\n'
    [ "$finish" = "length" ] && { echo "   WARNING: narrative cut off at the token limit"; truncated=$(( truncated + 1 )); }
    echo "   $(python3 -I "$N/meeting_steps.py" assemble "$dir/facts.txt" "$dir/$t/items.json" "$dir/$t/narrative.md" -o "$dir/$t/notes.md")"
    # C2. Check the final notes
    python3 -I "$N/check_attribution.py" "$dir/cleaned.txt" "$dir/$t/notes.md" -o "$dir/$t/notes-check.md" | sed -n '3,8p' || true
    wall=$(( SECONDS - t0 ))
    c="$dir/$t/notes-check.md"
    total="$(sed -n 's/^# Attribution check: \([0-9]*\) evidence quotes$/\1/p' "$c")"
    echo "   total ${wall} s"
    rows+="| meeting | $t | $wall | $gen_total | ${n_items:-0} | ${verified:-0} | $(( ${review:-0} + ${noev:-0} )) | ${total:-0} | $(count "$c" OK) | $(count "$c" 'WRONG SPEAKER') | $(count "$c" 'NOT FOUND') |"$'\n'
    python3 -I "$REPO_DIR/scripts/bench_record.py" pipeline --mode meeting --tier "$t" --secs "$wall" --tokens "$gen_total" \
      --items "${n_items:-0}" --verified "${verified:-0}" --review "$(( ${review:-0} + ${noev:-0} ))" --quotes "${total:-0}" \
      --ok "$(count "$c" OK)" --wrong "$(count "$c" 'WRONG SPEAKER')" --notfound "$(count "$c" 'NOT FOUND')" \
      --run-id "$run_id" --group "${RUN_GROUP:-}" --input-id "$input_id" --words "$input_words" --parts "$parts" \
      --extract-secs "$extract_secs" --narrative-secs "$narrative_secs" --truncated "$truncated" \
      --settings "think_extract=${THINK_EXTRACT:-800} think_compose=${THINK_COMPOSE:-1000} part_words=${PART_WORDS:-1100} cache_prompt=$CACHE_PROMPT" || true
  done
fi

{
  echo
  echo "### Notes pipeline with attribution check ($(date '+%Y-%m-%d %H:%M')): input and notes kept private"
  echo
  echo "Run $run_id, input $input_id, $input_words words, prompt cache $([ "$CACHE_PROMPT" = 1 ] && echo on || echo off)${RUN_GROUP:+, group $RUN_GROUP}."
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
