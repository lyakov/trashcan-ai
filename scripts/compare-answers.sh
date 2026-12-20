#!/usr/bin/env bash
# Ask several models the same 5 questions and save the answers side by side
# (docs/09-update-2026-12.md, step 9.5.3). Uses the running llama-server router.
#
# Usage: ./scripts/compare-answers.sh [model ...]
#        default models: quality try-gemma try-maple
#
# Output: docs/compare/answers-YYYY-MM-DD-HHMM.md
# Each model keeps its own defaults (thinking on where the preset has it on).
# Expect several minutes per model: thinking models think before answering.

set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck disable=SC1090
source "$HOME/.config/trashcan/env"
command -v jq >/dev/null || { echo "Missing jq" >&2; exit 1; }

# Wait up to 60 s for the server (it may have just been started).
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

models=("$@")
[ ${#models[@]} -eq 0 ] && models=(quality try-gemma try-maple)

mkdir -p "$REPO_DIR/docs/compare"
OUT="$REPO_DIR/docs/compare/answers-$(date '+%Y-%m-%d-%H%M').md"

# Question 4 is a short "summarize this document" task, using decision D14
# from this repo as the document.
doc="$(awk '/^## D14\./{f=1} /^## D1[5-9]\.|^---/{if(f)exit} f' "$REPO_DIR/docs/decisions.md")"

declare -a TITLES QUESTIONS
TITLES[1]="Coding"
QUESTIONS[1]='Write a Python function merge_intervals(intervals) that merges overlapping intervals given as a list of [start, end] pairs and returns them sorted by start. Include 3 short test cases using assert.'
TITLES[2]="Reasoning"
QUESTIONS[2]='A bat and a ball cost $1.10 in total. The bat costs $1.00 more than the ball. A second ball costs twice as much as the first ball. How much do the bat and both balls cost together? Show brief working, then give the final answer on its own line.'
TITLES[3]="Facts"
QUESTIONS[3]='Explain the difference between TCP and UDP in at most 5 bullet points, and name one well-known protocol that runs on each.'
TITLES[4]="Summarize a document"
QUESTIONS[4]="Summarize the following decision record in 3 sentences for a non-technical manager.

$doc"
TITLES[5]="Follow a format"
QUESTIONS[5]='Return only valid JSON, with no other text and no code fences: an array of the three largest cities in Japan by population of the city proper, each an object with keys "city", "prefecture" and "population_millions" (a number).'

EXPECT[2]='Correct final answer: $1.20 (ball $0.05, bat $1.05, second ball $0.10).'
EXPECT[5]='Checked by the script: valid JSON or not.'

{
  echo "# Answer comparison: $(date '+%Y-%m-%d %H:%M')"
  echo
  echo "Models: ${models[*]}. Same questions, each model with its own preset defaults."
  echo "Read each question's answers side by side and judge: correct, complete, clear, follows the instructions."
} > "$OUT"

declare -A summary
for q in 1 2 3 4 5; do
  {
    echo
    echo "## Q$q. ${TITLES[$q]}"
    echo
    if [ "$q" = 4 ]; then echo "> Summarize decision D14 (docs/decisions.md) in 3 sentences for a non-technical manager."
    else echo "> ${QUESTIONS[$q]}"; fi
    [ -n "${EXPECT[$q]:-}" ] && { echo; echo "_${EXPECT[$q]}_"; }
  } >> "$OUT"

  for m in "${models[@]}"; do
    echo "== Q$q ${TITLES[$q]}: $m (may take several minutes; do not press Ctrl+C)"
    t0=$SECONDS
    resp="$(jq -n --arg m "$m" --arg q "${QUESTIONS[$q]}" \
      '{model:$m, max_tokens:8192, messages:[{role:"user", content:$q}]}' \
      | curl -sS --max-time 1800 "$TRASHCAN_HOST/v1/chat/completions" \
          -H "Authorization: Bearer $TRASHCAN_API_KEY" -H "Content-Type: application/json" -d @- || true)"
    wall=$(( SECONDS - t0 ))
    answer="$(printf '%s' "$resp" | jq -r '.choices[0].message.content // empty' 2>/dev/null || true)"
    think="$(printf '%s' "$resp" | jq -r '.choices[0].message.reasoning_content // "" | length' 2>/dev/null || echo 0)"
    gen="$(printf '%s' "$resp" | jq -r '.timings.predicted_n // "?"' 2>/dev/null || echo '?')"
    tps="$(printf '%s' "$resp" | jq -r '(.timings.predicted_per_second // 0)*10|floor/10' 2>/dev/null || echo '?')"
    note=""
    if [ -z "$answer" ] && [ -z "$resp" ]; then
      echo "   No response at all. Is llama-server still running? Stopping." >&2
      exit 1
    fi
    if [ -z "$answer" ]; then
      answer="(no answer) $(printf '%s' "$resp" | head -c 400)"
      note="no answer"
    elif [ "$q" = 5 ]; then
      if printf '%s' "$answer" | jq -e 'type=="array" and length==3' >/dev/null 2>&1; then note="valid JSON"; else note="NOT valid JSON"; fi
    fi
    echo "   ${wall} s, ${gen} tokens, ${tps} tok/s${note:+, $note}"
    summary["$m"]+="| Q$q | $wall | $gen | $think | ${note:--} |"$'\n'
    {
      echo
      echo "### $m"
      echo
      echo "_${wall} s total, ${gen} tokens written, ${tps} tok/s, thinking ${think} characters${note:+, $note}_"
      echo
      printf '%s\n' "$answer"
    } >> "$OUT"
  done
done

{
  echo
  echo "## Timing summary"
  for m in "${models[@]}"; do
    echo
    echo "### $m"
    echo
    echo "| Question | Seconds | Tokens written | Thinking (characters) | Note |"
    echo "|---|---|---|---|---|"
    printf '%s' "${summary[$m]}"
  done
} >> "$OUT"

echo
echo "Saved: ${OUT#$REPO_DIR/}"
