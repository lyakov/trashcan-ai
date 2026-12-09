#!/usr/bin/env bash
# TrashCan AI temperature-based fan floor.
# Installed to /usr/local/sbin/trashcan-fan.sh, run by trashcan-fan.service.
# See docs/03-system-tuning.md section 3.4.1 and docs/decisions.md D9.
#
# Why: on this Mac Pro the SMC did not raise the fan above its minimum
# during a CPU stress test (83 C core, fan stayed at 1300 RPM). CPU and both
# GPUs share one heatsink and one fan, so this service raises the fan's
# MINIMUM speed with the hottest CPU or GPU temperature.
#
# Safety: it only sets fan1_min (a floor). The SMC stays in automatic control
# and can still run the fan faster. If this service crashes, the fan keeps its
# last floor. On a clean stop it returns the floor to MIN_RPM.

set -u

MIN_RPM="${MIN_RPM:-1300}"     # floor at or below T_LOW
MAX_RPM="${MAX_RPM:-1900}"     # floor at or above T_HIGH (clamped to fan1_max)
T_LOW="${T_LOW:-60}"           # C: start raising the fan above this
T_HIGH="${T_HIGH:-85}"         # C: full speed at or above this
INTERVAL="${INTERVAL:-5}"      # seconds between checks
STEP_DOWN="${STEP_DOWN:-50}"   # max RPM decrease per check (slow down gently)

# Paths can be overridden for testing.
HWMON_ROOT="${HWMON_ROOT:-/sys/class/hwmon}"
SMC_ROOT="${SMC_ROOT:-/sys/devices/platform/applesmc.768}"

log() { echo "trashcan-fan: $*"; }

find_fan_min() {
  local f
  for f in "$SMC_ROOT"/hwmon/hwmon*/fan1_min "$SMC_ROOT"/fan1_min; do
    [ -w "$f" ] && { echo "$f"; return 0; }
  done
  return 1
}

# Hottest temperature in whole degrees C across CPU cores (coretemp) and
# GPUs (amdgpu). Prints nothing if no sensor was readable.
hottest_temp() {
  local d name f v max=-1
  for d in "$HWMON_ROOT"/hwmon*; do
    name="$(cat "$d/name" 2>/dev/null)" || continue
    case "$name" in
      coretemp|amdgpu) ;;
      *) continue ;;
    esac
    for f in "$d"/temp*_input; do
      [ -r "$f" ] || continue
      v="$(cat "$f" 2>/dev/null)" || continue
      [[ "$v" =~ ^[0-9]+$ ]] || continue
      v=$(( v / 1000 ))
      (( v > max )) && max=$v
    done
  done
  (( max >= 0 )) && echo "$max"
}

target_rpm() {
  local t="$1"
  if (( t <= T_LOW )); then echo "$MIN_RPM"
  elif (( t >= T_HIGH )); then echo "$MAX_RPM"
  else echo $(( MIN_RPM + (t - T_LOW) * (MAX_RPM - MIN_RPM) / (T_HIGH - T_LOW) ))
  fi
}

FAN_MIN_FILE="$(find_fan_min)" || { log "ERROR: no writable fan1_min under $SMC_ROOT"; exit 1; }
FAN_DIR="$(dirname "$FAN_MIN_FILE")"
if [ -r "$FAN_DIR/fan1_max" ]; then
  hw_max="$(cat "$FAN_DIR/fan1_max")"
  (( MAX_RPM > hw_max )) && MAX_RPM=$hw_max
fi

current="$(cat "$FAN_MIN_FILE" 2>/dev/null || echo "$MIN_RPM")"
log "using $FAN_MIN_FILE; floor ${MIN_RPM}-${MAX_RPM} RPM for ${T_LOW}-${T_HIGH} C; start floor $current"

on_stop() {
  echo "$MIN_RPM" > "$FAN_MIN_FILE" 2>/dev/null
  log "stopped; floor set back to $MIN_RPM"
  exit 0
}
trap on_stop TERM INT

failed_reads=0
while true; do
  t="$(hottest_temp)"
  if [ -z "$t" ]; then
    failed_reads=$(( failed_reads + 1 ))
    # No temperature for 3 checks in a row: be safe and go to full floor.
    if (( failed_reads == 3 )); then
      log "WARN: no temperature readings; setting floor to $MAX_RPM"
      echo "$MAX_RPM" > "$FAN_MIN_FILE" && current=$MAX_RPM
    fi
  else
    failed_reads=0
    want="$(target_rpm "$t")"
    # Rise at once; fall slowly so the fan does not pulse up and down.
    if (( want < current - STEP_DOWN )); then
      want=$(( current - STEP_DOWN ))
    fi
    if (( want != current )); then
      if echo "$want" > "$FAN_MIN_FILE"; then
        (( want - current >= 100 || current - want >= 100 )) && log "hottest ${t} C, floor $current -> $want RPM"
        current=$want
      else
        log "WARN: could not write $FAN_MIN_FILE"
      fi
    fi
  fi
  sleep "$INTERVAL" &
  wait $!
done
