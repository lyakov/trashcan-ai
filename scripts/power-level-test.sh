#!/usr/bin/env bash
# Compare GPU power level "high" (current, set by trashcan-tune) with "auto":
# idle power from the dashboard, and llama-bench speed under auto.
# Temporary: always restores "high" at the end, also on Ctrl+C or error.
# Needs: trashcan-dash running (port 8090). Run inside tmux; takes about 10 min.
# Decision D12 open question; results appended to docs/benchmarks.md.

set -u
REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$REPO_DIR/docs/benchmarks.md"
DASH="http://127.0.0.1:8090/api/now"
LEVEL_FILES=(/sys/class/drm/card*/device/power_dpm_force_performance_level)

set_level() {
  for f in "${LEVEL_FILES[@]}"; do echo "$1" | sudo tee "$f" > /dev/null; done
  echo "GPU power level now: $(cat "${LEVEL_FILES[@]}" | tr '\n' ' ')"
}

restore() {
  echo
  echo "== Restoring: power level high, llama-server running"
  sudo systemctl restart trashcan-tune
  echo "GPU power level now: $(cat "${LEVEL_FILES[@]}" | tr '\n' ' ')"
  sudo systemctl start llama-server
  systemctl is-active llama-server > /dev/null && echo "llama-server: active"
}
trap restore EXIT

# Average system W, GPU W and hottest GPU temp over N seconds (one sample every 3 s).
measure() {
  local secs=$1 n=0 sys=0 gpu=0 temp=0 j
  for _ in $(seq 1 $(( secs / 3 ))); do
    j=$(curl -s "$DASH") || continue
    read -r a b c < <(echo "$j" | jq -r '[.power.system_w // 0, .power.gpu_w // 0, ([.gpus[].temp_c] | max // 0)] | @tsv')
    sys=$(echo "$sys + $a" | bc); gpu=$(echo "$gpu + $b" | bc); temp=$(echo "$temp + $c" | bc); n=$((n + 1))
    sleep 3
  done
  [ "$n" -gt 0 ] || { echo "0 0 0"; return; }
  echo "$(echo "scale=0; $sys / $n" | bc) $(echo "scale=0; $gpu / $n" | bc) $(echo "scale=0; $temp / $n" | bc)"
}

command -v bc > /dev/null || { echo "Missing bc: sudo pacman -S --needed bc" >&2; exit 1; }
curl -s "$DASH" > /dev/null || { echo "Dashboard not reachable at $DASH" >&2; exit 1; }
sudo -v || exit 1

echo "== 1/4 Idle with power level high (60 s). Do not use the models during the test."
set_level high
sleep 10
read -r HS HG HT < <(measure 60)
echo "   system ${HS} W, GPUs ${HG} W, hottest GPU ${HT} C"

echo "== 2/4 Idle with power level auto (30 s settle + 60 s)"
set_level auto
sleep 30
read -r AS AG AT < <(measure 60)
echo "   system ${AS} W, GPUs ${AG} W, hottest GPU ${AT} C"

echo "== 3/4 Speed with power level auto (llama-bench, about 6 min)"
sudo systemctl stop llama-server
{
  echo
  echo "### GPU power level auto (test, 2026-12-19 power-level-test.sh): compare with the high-level runs above"
} >> "$OUT"
REPS=2 "$REPO_DIR/scripts/bench.sh" code | grep -E 'pp512|tg128' | tee /tmp/plt-code.txt
REPS=2 "$REPO_DIR/scripts/bench.sh" quality | grep -E 'pp512|tg128' | tee /tmp/plt-quality.txt

val() { grep "$2" "$1" | awk -F'|' '{print $(NF-1)}' | awk '{print $1}'; }

echo "== 4/4 Summary"
{
  echo
  echo "#### Power level high vs auto (idle 60 s averages from the dashboard; speed from llama-bench)"
  echo
  echo "| Measure | high | auto |"
  echo "|---|---|---|"
  echo "| Idle system power (SMC) | ${HS} W | ${AS} W |"
  echo "| Idle GPU power (SMC) | ${HG} W | ${AG} W |"
  echo "| Idle hottest GPU | ${HT} C | ${AT} C |"
  echo "| code pp512 / tg128 | 147.5 / 19.7 (Phase 7) | $(val /tmp/plt-code.txt pp512) / $(val /tmp/plt-code.txt tg128) |"
  echo "| quality pp512 / tg128 | 86.3 / 16.0 (Phase 7) | $(val /tmp/plt-quality.txt pp512) / $(val /tmp/plt-quality.txt tg128) |"
} | tee -a "$OUT"
echo
echo "Results appended to docs/benchmarks.md. Restoring now."
