# Phase 3: System tuning and remote access

**Goal:** Make the machine reachable over SSH, keep it cool and predictable under load, and stop it from trying to sleep.
**Time:** About 1 hour including the stress test.

---

## 3.0 Snapshot first

**Why:** Every step below changes system files. A snapshot gives you a one-step way back.

```bash
omarchy snapshot create
```

Make this a habit before any phase that touches `/etc`, packages, the kernel or the bootloader. `CLAUDE.md` tells Claude Code to do the same.

---

## 3.1 SSH access

**Why:** From here on, the recommended way to work is from another computer over SSH, including running Claude Code. If the desktop or the GPU stack breaks, your session survives.

```bash
sudo pacman -S --needed openssh
sudo systemctl enable --now sshd
```

From your **other computer**, copy your SSH key over and test it:

```bash
ssh-copy-id <your-user>@trashcan      # or use the IP address
ssh <your-user>@trashcan
```

**Optional hardening, once key login works:** create `/etc/ssh/sshd_config.d/10-keys-only.conf` with

```
PasswordAuthentication no
KbdInteractiveAuthentication no
```

then `sudo systemctl restart sshd`. Keep your current SSH session open while you test a new one, so a typo can't lock you out.

---

## 3.2 Firewall

**Why:** The model API and Open WebUI will listen on your network. Only your home network should reach them.

Check what is already there:

```bash
sudo ufw status verbose
```

If `ufw` is not installed: `sudo pacman -S --needed ufw && sudo systemctl enable --now ufw`.

Allow SSH, the model API, the embedding API and Open WebUI from your home network only. Replace `192.168.1.0/24` with your network (the first three numbers of your IP from `ip -br addr`, then `.0/24`):

```bash
LAN=192.168.1.0/24
sudo ufw default deny incoming
sudo ufw allow from $LAN to any port 22 proto tcp     # SSH
sudo ufw allow from $LAN to any port 8080 proto tcp   # llama-server (chat models)
sudo ufw allow from $LAN to any port 8081 proto tcp   # llama-server (embeddings)
sudo ufw allow from $LAN to any port 3000 proto tcp   # Open WebUI
sudo ufw enable
sudo ufw status numbered
```

**Do not** forward any of these ports on your router. Remote access from outside the house (for example Tailscale) is a deferred item.

---

## 3.3 Disable sleep and hibernate

**Why:** Suspend and resume are unreliable on this Mac under Linux, and a GPU that fails to wake up mid-job is hard to recover. The plan is simple: power on when needed, power off when done.

```bash
sudo systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target
```

To undo later: same command with `unmask`.

---

## 3.4 Hardware tuning service

**What it does,** each boot, via one small script (`config/system/trashcan-tune.sh`):

| Setting | Value | Why |
|---|---|---|
| CPU power profile and governor | `performance` | Stops the CPU from clocking down between tokens. Large effect on the CPU-heavy quality tier |
| Transparent Huge Pages | `always` | Fewer memory page lookups for multi-GB model weights. TrashCanAI measured about +60% on CPU-only 14B generation |
| GPU power level | `high` | Keeps the D700s at full clocks instead of ramping up per request |
| Fan floor | 1300 RPM (fan range 790 to 1900) | The Mac Pro has one fan for the whole thermal core. A higher floor keeps temperatures steady instead of saw-toothing. The SMC still raises the fan above this when needed |

**Trade-off:** More heat and noise at idle. That is acceptable because the machine only runs when you are using it. To soften it, lower `FAN_MIN` or remove the GPU line in the script.

Install and start it:

```bash
cd ~/trashcan-ai
sudo install -m 0755 config/system/trashcan-tune.sh /usr/local/sbin/trashcan-tune.sh
sudo install -m 0644 config/systemd/trashcan-tune.service /etc/systemd/system/trashcan-tune.service
sudo systemctl daemon-reload
sudo systemctl enable --now trashcan-tune.service
systemctl status trashcan-tune.service --no-pager
```

Check that the settings took:

```bash
cat /sys/kernel/mm/transparent_hugepage/enabled            # [always] is selected
cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor  # performance
cat /sys/class/drm/card*/device/power_dpm_force_performance_level   # high
cat /sys/devices/platform/applesmc.768/hwmon/hwmon*/fan1_min   # 1300
```

---

## 3.5 Stress test

**Why:** Find thermal problems now, with no model involved, rather than in the middle of a long generation. A 2013 Mac Pro may have 10+ year old thermal paste.

```bash
sudo pacman -S --needed stress-ng
# Terminal 1: watch temperatures and fan
watch -n 2 sensors
# Terminal 2: load all 24 threads for 10 minutes
stress-ng --cpu 24 --timeout 600
```

**Pass:** CPU temperatures level off (typically under about 85 C) and the fan ramps up smoothly. **Fail:** temperatures keep climbing toward 95 C or more, or the machine shuts down. In that case stop and look at cleaning the heatsink and fan or replacing the thermal paste before going further.

GPU stress comes later with the benchmarks (Phase 7).

---

## 3.6 Claude Code on the Mac Pro (optional, recommended)

**Why:** From Phase 4 on, most work is building, benchmarking and editing config, which an agent that can run commands handles well. The repo's `CLAUDE.md` gives it the hardware limits and safety rules.

1. Check whether it is already available: `command -v claude`. Omarchy's agents panel can set it up; otherwise install it following Anthropic's Claude Code documentation.
2. Work over SSH from your other computer:

   ```bash
   ssh <your-user>@trashcan
   cd ~/trashcan-ai
   claude
   ```

3. Keep permission prompts on. Do not run it in skip-permissions mode on this machine.

---

## 3.7 Commit

Record that Phase 3 is done in the README status table and commit:

```bash
cd ~/trashcan-ai
git add -A && git commit -m "Phase 3 complete: SSH, firewall, sleep disabled, tuning service" && git push
```

---

## Exit criteria

- [ ] SSH with key login works from another computer
- [ ] Firewall active, only LAN allowed on 22, 8080, 8081, 3000
- [ ] Sleep targets masked
- [ ] `trashcan-tune.service` active, all four settings confirmed
- [ ] 10-minute CPU stress test passes

Next: [Phase 4: Build llama.cpp](04-build-llama-cpp.md)
