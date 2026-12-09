#!/usr/bin/env bash
# Health check for the TrashCan AI GPU stack. Run after install (Phase 2)
# and after every system update (Phase 8). Prints RESULT: PASS or FAIL.

set -u
fail=0
pass() { printf '  [ OK ] %s\n' "$*"; }
bad()  { printf '  [FAIL] %s\n' "$*"; fail=1; }
info() { printf '  [info] %s\n' "$*"; }

echo "== System"
info "date:   $(date -Is)"
info "kernel: $(uname -r)"
if command -v pacman >/dev/null; then
  info "mesa:   $(pacman -Q mesa 2>/dev/null || echo 'not installed')"
  info "radv:   $(pacman -Q vulkan-radeon 2>/dev/null || echo 'not installed')"
fi

echo "== Kernel driver (expect amdgpu on 2 GPUs)"
amd_total=$(lspci -d 1002: -nn 2>/dev/null | grep -cE 'VGA|Display' || true)
amd_ok=$(lspci -d 1002: -nnk 2>/dev/null | grep -A3 -E 'VGA|Display' | grep -c 'Kernel driver in use: amdgpu' || true)
info "AMD display devices found: $amd_total"
if [ "$amd_ok" -ge 2 ]; then pass "$amd_ok GPU(s) on amdgpu"; else bad "only $amd_ok GPU(s) on amdgpu (see docs/02-hardware-validation.md section 2.6)"; fi

echo "== Vulkan (expect 2 RADV devices)"
if command -v vulkaninfo >/dev/null; then
  radv=$(vulkaninfo --summary 2>/dev/null | grep -E 'deviceName' | grep -ci 'radv' || true)
  vulkaninfo --summary 2>/dev/null | grep -E 'deviceName' | sed 's/^/         /'
  if [ "$radv" -ge 2 ]; then pass "$radv RADV device(s)"; else bad "only $radv RADV device(s)"; fi
else
  bad "vulkaninfo missing (sudo pacman -S vulkan-tools)"
fi

echo "== VRAM per card"
for d in /sys/class/drm/card*/device; do
  [ -r "$d/mem_info_vram_total" ] || continue
  total=$(( $(cat "$d/mem_info_vram_total") / 1048576 ))
  used=$(( $(cat "$d/mem_info_vram_used") / 1048576 ))
  level=$(cat "$d/power_dpm_force_performance_level" 2>/dev/null || echo n/a)
  info "$(basename "$(dirname "$d")"): ${used} / ${total} MiB used, power level: $level"
done

echo "== llama.cpp devices"
if [ -x /opt/llama.cpp/bin/llama-server ]; then
  vk=$(/opt/llama.cpp/bin/llama-server --list-devices 2>&1 | grep -c 'Vulkan[0-9]' || true)
  /opt/llama.cpp/bin/llama-server --list-devices 2>&1 | grep 'Vulkan[0-9]' | sed 's/^/         /'
  if [ "$vk" -ge 2 ]; then pass "llama.cpp sees $vk Vulkan device(s)"; else bad "llama.cpp sees $vk Vulkan device(s)"; fi
else
  info "llama.cpp not installed yet (Phase 4)"
fi

echo "== Cooling and tuning"
smc=/sys/devices/platform/applesmc.768
fan_in="$(find "$smc" -maxdepth 3 -name fan1_input 2>/dev/null | head -1)"
if [ -n "$fan_in" ]; then
  fd="$(dirname "$fan_in")"
  pass "applesmc fan1: $(cat "$fd/fan1_input") RPM (min $(cat "$fd/fan1_min" 2>/dev/null), max $(cat "$fd/fan1_max" 2>/dev/null)) in $fd"
elif [ -d "$smc" ]; then
  bad "applesmc present but no fan1_input found under $smc"
else
  bad "applesmc not found (fan control unavailable)"
fi
info "THP: $(cat /sys/kernel/mm/transparent_hugepage/enabled 2>/dev/null)"
info "governor: $(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null || echo n/a)"
if command -v sensors >/dev/null; then
  sensors 2>/dev/null | grep -E 'TC0P|TC0D|TCXC|Package|Core 0|edge' | head -6 | sed 's/^/         /'
fi

echo "== Services"
for s in trashcan-tune trashcan-fan llama-server llama-embed; do
  if systemctl cat "$s.service" >/dev/null 2>&1; then
    info "$s: $(systemctl is-active "$s" 2>/dev/null)"
  fi
done

echo
if [ "$fail" -eq 0 ]; then echo "RESULT: PASS"; else echo "RESULT: FAIL"; fi
exit "$fail"
