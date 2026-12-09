# Phase 2: Hardware validation

**Goal:** Prove that both D700s run on the `amdgpu` driver and show up as two Vulkan devices, and that sensors, fan and network work. Get this repo onto the machine.
**Time:** 20 to 30 minutes.
**Why this phase is a gate:** llama.cpp can only use what the Vulkan loader exposes. If Vulkan sees one GPU, or none, nothing later will fix that. Stop here until the checks pass.

All commands run in a terminal on the Mac Pro (Super + Enter).

---

## 2.1 Install the inspection tools

```bash
sudo pacman -S --needed pciutils vulkan-tools vulkan-radeon vulkan-icd-loader \
  lm_sensors git github-cli jq
```

| Package | Why |
|---|---|
| `pciutils` | `lspci`, shows which kernel driver each GPU uses |
| `vulkan-tools` | `vulkaninfo`, lists Vulkan devices |
| `vulkan-radeon` | Mesa's RADV, the Vulkan driver for AMD GPUs |
| `lm_sensors` | `sensors`, reads temperatures and fan speed |
| `git`, `github-cli`, `jq` | Repo access and the helper scripts |

---

## 2.2 Check the kernel driver

```bash
lspci -nnk | grep -A3 -E "VGA|Display"
```

**Expected:** two FirePro entries, each with:

```
Kernel driver in use: amdgpu
```

If either says `radeon`, go to **2.6 Fallback** before continuing.

---

## 2.3 Check Vulkan

```bash
vulkaninfo --summary | grep -E "deviceName|driverName|apiVersion"
```

**Expected:** two GPUs, each listed as **AMD Radeon / FirePro (RADV TAHITI)** with driver `radv`. You may also see `llvmpipe`, which is a software renderer; ignore it.

If you see only one RADV device, check 2.2 again. Both cards must be on `amdgpu`.

---

## 2.4 Check VRAM, sensors, fan and network

```bash
# VRAM per card in bytes; expect about 6442450944 (6 GiB) on each
cat /sys/class/drm/card*/device/mem_info_vram_total

# VRAM in use; the card driving your monitor will show a few hundred MB used
cat /sys/class/drm/card*/device/mem_info_vram_used

# Temperatures and fan; look for the applesmc section and its "Main" fan line.
# The GPU sections also show "fan1: N/A" and a pwm value: the D700s have no
# fans of their own (the one system fan cools everything), so ignore those.
sensors

# Fan speed, minimum and maximum straight from the SMC
# (the files sit in a hwmon subfolder whose number can change between boots)
cat /sys/devices/platform/applesmc.768/hwmon/hwmon*/fan1_{input,min,max}

# Network
ip -br addr
```

**Why look at VRAM used:** The GPU that drives the desktop gives up some of its 6 GB to the display. That is fine, but it is the reason the larger models are tuned to leave headroom on card 0.

**Note the GPU numbering:** The card names (`card0`, `card1`, and so on) may not start at 0. The scripts use globs, so the exact numbers don't matter.

---

## 2.5 Get this repo onto the machine

Log in to GitHub (choose HTTPS and log in through the browser when asked):

```bash
gh auth login
gh repo clone lyakov/trashcan-ai ~/trashcan-ai
cd ~/trashcan-ai
```

Then run the automated check, which repeats 2.2 to 2.4 and returns a clear pass or fail:

```bash
./scripts/verify-gpu.sh
```

**Expected last line:** `RESULT: PASS`. Save the output into `docs/hardware.md` with your Phase 0 hardware notes and commit it, so there is a record of a known-good state.

---

## 2.6 Fallback: force `amdgpu` (only if 2.2 showed `radeon`)

**Why this works:** Both drivers can claim Southern Islands GPUs. These module options tell `radeon` to step aside and `amdgpu` to take them. Putting the options in `modprobe.d` works no matter which bootloader is used (Omarchy 4.6 uses systemd-boot, not GRUB, so the GRUB steps in the inspiration sources do not apply).

```bash
sudo cp ~/trashcan-ai/config/modprobe/amdgpu-si.conf /etc/modprobe.d/amdgpu-si.conf
sudo mkinitcpio -P      # rebuild the boot image so the options apply at early boot
systemctl reboot
```

After the reboot, repeat 2.2 and 2.3.

**If it still fails:** Add the options as kernel parameters as well. First see how Omarchy boots:

```bash
bootctl status
cat /proc/cmdline
ls /etc/kernel/cmdline 2>/dev/null && echo "UKI cmdline file present"
```

- If `/etc/kernel/cmdline` exists (unified kernel image): append `radeon.si_support=0 amdgpu.si_support=1` to the single line in that file, then run `sudo mkinitcpio -P`.
- Otherwise: append the same text to the `options` line of the entry in `/boot/loader/entries/` that matches the running kernel.

Take a snapshot first (`omarchy snapshot create`), and ask in the Omarchy Discord channel `#omarchy-on-other` if neither path is obvious on your install.

---

## Exit criteria

- [ ] Both GPUs show `Kernel driver in use: amdgpu`
- [ ] `vulkaninfo` lists two RADV TAHITI devices
- [ ] Each card reports about 6 GiB VRAM
- [ ] `sensors` shows applesmc temperatures and the fan speed
- [ ] Repo cloned to `~/trashcan-ai`, and `./scripts/verify-gpu.sh` prints `RESULT: PASS`

Next: [Phase 3: System tuning](03-system-tuning.md). From here on you can work through Claude Code on the Mac Pro over SSH (see the README).
