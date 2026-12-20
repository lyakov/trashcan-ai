#!/usr/bin/env bash
# Summarization test: send one text file to several tiers with the same
# instruction and save each answer. Inputs and answers stay in private/
# (git-ignored); only a timing table goes to docs/benchmarks.md, with no text
# from the input or the answers.
#
# Usage: ./scripts/summarize-test.sh private/<input>.txt [tier ...]
#        default tiers: fast code code-think quality quality-next
# Options (environment variables):
#   PROMPT_FILE=private/<prompt>.txt   use this instruction instead of the built-in
#                                      email-summary one (must also be in private/)
#   MAX_TOKENS=8192                    answer budget, thinking included
# Output: private/<input>-answers-YYYY-MM-DD-HHMM.md

set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
OUT_PUBLIC="$REPO_DIR/docs/benchmarks.md"
# shellcheck disable=SC1090
source "$HOME/.config/trashcan/env"
command -v jq >/dev/null || { echo "Missing jq" >&2; exit 1; }

input="${1:-}"
[ -f "$input" ] || { echo "Usage: $0 private/<input>.txt [tier ...]" >&2; exit 1; }
case "$(realpath "$input")" in
  "$REPO_DIR"/private/*) ;;
  *) echo "Put the input in $REPO_DIR/private/ so it can never be committed." >&2; exit 1 ;;
esac
shift
tiers=("$@")
[ ${#tiers[@]} -eq 0 ] && tiers=(fast code code-think quality quality-next)

for i in $(seq 1 30); do
  code="$(curl -s -o /dev/null -w '%{http_code}' "$TRASHCAN_HOST/health" -H "Authorization: Bearer $TRASHCAN_API_KEY" || true)"
  [ "$code" = "200" ] && break
  [ "$i" = 1 ] && echo "Waiting for llama-server at $TRASHCAN_HOST ..."
  sleep 2
done
[ "$code" = "200" ] || { echo "llama-server is not answering at $TRASHCAN_HOST" >&2; exit 1; }

instruction='Summarize this email thread for a project manager. Use only facts stated in the thread; do not invent names, dates or details. Give:
1. A summary in at most 3 sentences.
2. Open action items as a list: what, owner (by role), due date or "none given".
3. Risks or concerns, at most 3 bullets.'

if [ -n "${PROMPT_FILE:-}" ]; then
  case "$(realpath "$PROMPT_FILE")" in
    "$REPO_DIR"/private/*) instruction="$(cat "$PROMPT_FILE")" ;;
    *) echo "PROMPT_FILE must be in $REPO_DIR/private/" >&2; exit 1 ;;
  esac
fi
MAX_TOKENS="${MAX_TOKENS:-8192}"

text="$(cat "$input")"
base="$(basename "$input" .txt)"
OUT="$REPO_DIR/private/$base-answers-$(date '+%Y-%m-%d-%H%M').md"
{ echo "# Summarization test: $base, $(date '+%Y-%m-%d %H:%M')"; echo; echo "Instruction:"; echo; echo "$instruction"; } > "$OUT"

rows=""
for t in "${tiers[@]}"; do
  echo "== $t (may take a few minutes; do not press Ctrl+C)"
  t0=$SECONDS
  resp="$(jq -n --arg m "$t" --arg q "$instruction

--- TEXT START ---
$text
--- TEXT END ---" --argjson mt "$MAX_TOKENS" '{model:$m, max_tokens:$mt, messages:[{role:"user", content:$q}]}' \
    | curl -sS --max-time 1800 "$TRASHCAN_HOST/v1/chat/completions" \
        -H "Authorization: Bearer $TRASHCAN_API_KEY" -H "Content-Type: application/json" -d @- || true)"
  wall=$(( SECONDS - t0 ))
  [ -n "$resp" ] || { echo "   No response. Is llama-server running? Stopping." >&2; exit 1; }
  answer="$(printf '%s' "$resp" | jq -r '.choices[0].message.content // empty' 2>/dev/null || true)"
  gen="$(printf '%s' "$resp" | jq -r '.timings.predicted_n // "?"' 2>/dev/null || echo '?')"
  tps="$(printf '%s' "$resp" | jq -r '(.timings.predicted_per_second // 0)*10|floor/10' 2>/dev/null || echo '?')"
  think="$(printf '%s' "$resp" | jq -r '.choices[0].message.reasoning_content // "" | length' 2>/dev/null || echo 0)"
  [ -n "$answer" ] || answer="(no answer) $(printf '%s' "$resp" | head -c 300)"
  finish="$(printf '%s' "$resp" | jq -r '.choices[0].finish_reason // "?"' 2>/dev/null || echo '?')"
  [ "$finish" = "length" ] && echo "   WARNING: answer cut off at MAX_TOKENS ($MAX_TOKENS)"
  echo "   ${wall} s, ${gen} tokens, ${tps} tok/s"
  rows+="| $t | $wall | $gen | $tps | $think |"$'\n'
  { echo; echo "## $t"; echo; echo "_${wall} s, ${gen} tokens, ${tps} tok/s, thinking ${think} characters_"; echo; printf '%s\n' "$answer"; } >> "$OUT"
done

{
  echo
  echo "### Summarization test ($(date '+%Y-%m-%d %H:%M')): input kept private, see D16 or the session notes for scores"
  echo
  echo "| Tier | Seconds | Tokens written | tok/s | Thinking (characters) |"
  echo "|---|---|---|---|---|"
  printf '%s' "$rows"
} >> "$OUT_PUBLIC"

echo
echo "Answers (private, not committed): ${OUT#$REPO_DIR/}"
echo "Timing table appended to docs/benchmarks.md"
