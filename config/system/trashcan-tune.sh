#!/usr/bin/env bash
# TrashCan AI hardware tuning. Installed to /usr/local/sbin/trashcan-tune.sh
# and run at boot by trashcan-tune.service. See docs/03-system-tuning.md.
#
# Each step is independent: a failure is logged and the rest still run.

set -u

FAN_MIN="${FAN_MIN:-1300}"          # fan floor in RPM; the SMC still ramps above it
GPU_LEVEL="${GPU_LEVEL:-auto}"      # amdgpu power level: auto | low | high
                                    # auto since D13: idle 70 W vs 152 W with high; quality writes ~6% slower
THP_MODE="${THP_MODE:-always}"      # transparent huge pages: always | madvise | never

log() { echo "trashcan-tune: $*"; }

# 1. CPU: performance profile (if power-profiles-daemon is present) and governor.
if command -v powerprofilesctl >/dev/null 2>&1; then
  powerprofilesctl set performance && log "power profile: performance" \
    || log "WARN: powerprofilesctl failed"
fi
for g in /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor; do
  [ -w "$g" ] && echo performance > "$g" 2>/dev/null
done
log "governor cpu0: $(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null || echo n/a)"

# 2. Transparent huge pages.
if [ -w /sys/kernel/mm/transparent_hugepage/enabled ]; then
  echo "$THP_MODE" > /sys/kernel/mm/transparent_hugepage/enabled && log "THP: $THP_MODE"
else
  log "WARN: THP control not found"
fi

# 3. GPU power level on every amdgpu card.
found_gpu=0
for f in /sys/class/drm/card*/device/power_dpm_force_performance_level; do
  [ -w "$f" ] || continue
  if echo "$GPU_LEVEL" > "$f" 2>/dev/null; then
    found_gpu=$((found_gpu + 1))
  else
    log "WARN: could not set $f"
  fi
done
log "GPU power level $GPU_LEVEL set on $found_gpu card(s)"

# 4. Fan floor through the Apple SMC driver. On current kernels the fan files
# live in a hwmon subfolder whose number can change between boots
# (for example /sys/devices/platform/applesmc.768/hwmon/hwmon2/fan1_min).
# Fan range on this Mac Pro: 790 to 1900 RPM.
smc=/sys/devices/platform/applesmc.768
if [ -d "$smc" ]; then
  set_fan=0
  for f in "$smc"/fan*_min "$smc"/hwmon/hwmon*/fan*_min; do
    [ -w "$f" ] || continue
    echo "$FAN_MIN" > "$f" && log "$f = $FAN_MIN" && set_fan=$((set_fan + 1))
  done
  [ "$set_fan" -gt 0 ] || log "WARN: no writable fan*_min file under $smc"
else
  log "WARN: applesmc not found; fan floor not set"
fi

exit 0
