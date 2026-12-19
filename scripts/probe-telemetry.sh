#!/usr/bin/env bash
# Read-only probe for the telemetry dashboard (decision D12, step 1).
# Finds which power, GPU and model data this Mac Pro exposes.
# Changes nothing. Uses sudo only to READ root-only counters and to page
# through the Apple SMC's sensor list (selecting a list index is not a write
# to any setting).
#
# Usage:
#   ./scripts/probe-telemetry.sh           # idle samples
#   ./scripts/probe-telemetry.sh --load    # also samples during a quality request
#
# Output: docs/probe/telemetry-probe-<date>.txt (commit and push it).

set -u
REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
OUT_DIR="$REPO_DIR/docs/probe"
OUT="$OUT_DIR/telemetry-probe-$(date +%F).txt"
LOAD=0; [ "${1:-}" = "--load" ] && LOAD=1
mkdir -p "$OUT_DIR"

sudo -v || { echo "sudo needed for RAPL and SMC reads" >&2; exit 1; }

{
echo "# Telemetry probe $(date -Is), kernel $(uname -r)"

echo; echo "## 1. RAPL (CPU energy counters)"
for d in /sys/class/powercap/intel-rapl*; do
  [ -e "$d/name" ] || continue
  echo "$(basename "$d"): name=$(cat "$d/name") readable_by_user=$([ -r "$d/energy_uj" ] && echo yes || echo no) max_range_uj=$(cat "$d/max_energy_range_uj" 2>/dev/null)"
done
rapl_w() {   # average watts over 2 s for each RAPL domain
  local d a b
  declare -A e1
  for d in /sys/class/powercap/intel-rapl*; do [ -e "$d/energy_uj" ] && e1[$d]=$(sudo cat "$d/energy_uj"); done
  sleep 2
  for d in "${!e1[@]}"; do
    a=${e1[$d]}; b=$(sudo cat "$d/energy_uj")
    echo "  $(basename "$d") ($(cat "$d/name")): $(( (b - a) / 2000000 )) W"
  done | sort
}
echo "Idle watts:"; rapl_w

echo; echo "## 2. GPU files (amdgpu)"
for c in /sys/class/drm/card[0-9]; do
  dev="$c/device"; [ -e "$dev/gpu_busy_percent" ] || continue
  echo "$(basename "$c"): busy=$(cat "$dev/gpu_busy_percent")% vram_used=$(( $(cat "$dev/mem_info_vram_used") / 1048576 ))MiB level=$(cat "$dev/power_dpm_force_performance_level")"
  echo "  sclk: $(tr '\n' ' ' < "$dev/pp_dpm_sclk" 2>/dev/null)"
  echo "  mclk: $(tr '\n' ' ' < "$dev/pp_dpm_mclk" 2>/dev/null)"
  for h in "$dev"/hwmon/hwmon*; do
    files=""; for f in "$h"/temp[0-9]* "$h"/power[0-9]* "$h"/in[0-9]* "$h"/curr[0-9]* "$h"/freq[0-9]*; do [ -e "$f" ] && files+="$(basename "$f") "; done
    echo "  hwmon $(basename "$h") files: $files"
    for f in "$h"/power1_average "$h"/power1_input "$h"/power1_cap; do
      [ -r "$f" ] && echo "    $(basename "$f") = $(cat "$f") uW"
    done
  done
done

echo; echo "## 3. Apple SMC keys (power, current, voltage, temperature)"
SMC=/sys/devices/platform/applesmc.768
if [ -d "$SMC" ]; then
  n=$(cat "$SMC/key_count")
  echo "key_count=$n"
  smc_dump() {   # prints NAME TYPE HEXDATA for keys starting with P, I, V, T
    sudo bash -c '
      SMC='"$SMC"'; n=$(cat $SMC/key_count)
      for ((i=0; i<n; i++)); do
        echo $i > $SMC/key_at_index 2>/dev/null || continue
        name=$(cat $SMC/key_at_index_name 2>/dev/null)
        case "$name" in P*|I*|V*|T*) ;; *) continue ;; esac
        type=$(cat $SMC/key_at_index_type 2>/dev/null | tr -d "\0 ")
        data=$(od -An -tx1 $SMC/key_at_index_data 2>/dev/null | tr -s " \n" " ")
        echo "$name $type $data"
      done'
  }
  smc_dump > /tmp/smc1.txt
  sleep 3
  smc_dump > /tmp/smc2.txt
  echo "Idle, two samples 3 s apart. CHANGED marks keys whose value moved:"
  paste -d'|' /tmp/smc1.txt /tmp/smc2.txt | awk -F'|' '{ split($1,a," "); split($2,b," "); mark=($1!=$2)?"  CHANGED -> " substr($2, length(b[1])+length(b[2])+3):""; print $1 mark }'
else
  echo "applesmc not found"
fi

echo; echo "## 4. llama-server router"
if [ -r "$HOME/.config/trashcan/env" ]; then
  # shellcheck disable=SC1091
  . "$HOME/.config/trashcan/env"
  echo "### /models (id and status only)"
  curl -s "$TRASHCAN_HOST/v1/models" -H "Authorization: Bearer $TRASHCAN_API_KEY" \
    | jq -r '.data[] | "\(.id): \(.status.value)"' 2>/dev/null
  echo "### /metrics (router)"
  curl -s "$TRASHCAN_HOST/metrics" -H "Authorization: Bearer $TRASHCAN_API_KEY" | head -60
  echo "### /metrics?model=code (per-model, if the router supports it)"
  curl -s "$TRASHCAN_HOST/metrics?model=code" -H "Authorization: Bearer $TRASHCAN_API_KEY" | head -40
  echo "### /slots?model=code"
  curl -s "$TRASHCAN_HOST/slots?model=code" -H "Authorization: Bearer $TRASHCAN_API_KEY" | head -c 800; echo
else
  echo "$HOME/.config/trashcan/env not found"
fi

if [ "$LOAD" = 1 ] && [ -n "${TRASHCAN_HOST:-}" ]; then
  echo; echo "## 5. Under load (quality request running)"
  curl -s "$TRASHCAN_HOST/v1/chat/completions" -H "Authorization: Bearer $TRASHCAN_API_KEY" \
    -H "Content-Type: application/json" \
    -d '{"model":"quality","max_tokens":400,"messages":[{"role":"user","content":"Write a 300-word story about a fan that learned to spin faster."}]}' \
    -o /dev/null &
  REQ=$!
  echo "Waiting 40 s for the model to load and start generating..."
  sleep 40
  echo "RAPL under load:"; rapl_w
  for c in /sys/class/drm/card[0-9]; do
    dev="$c/device"; [ -e "$dev/gpu_busy_percent" ] || continue
    echo "$(basename "$c"): busy=$(cat "$dev/gpu_busy_percent")% vram_used=$(( $(cat "$dev/mem_info_vram_used") / 1048576 ))MiB"
  done
  if [ -d "$SMC" ]; then
    smc_dump > /tmp/smc3.txt
    echo "SMC keys that differ from idle:"
    diff <(cat /tmp/smc1.txt) /tmp/smc3.txt | grep '^>' | sed 's/^> /  /'
  fi
  echo "### /metrics during load"
  curl -s "$TRASHCAN_HOST/metrics" -H "Authorization: Bearer $TRASHCAN_API_KEY" | grep -v '^#' | head -30
  wait "$REQ" 2>/dev/null
fi
} > "$OUT" 2>&1

echo "Probe written to $OUT ($(wc -l < "$OUT") lines)"
echo "Next: git add docs/probe && git commit -m 'Telemetry probe' && git pull --rebase && git push"
