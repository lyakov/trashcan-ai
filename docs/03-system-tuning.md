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

## 3.1 SSH access from Windows PowerShell

**Why:** From here on, the recommended way to work is from your Windows PC over SSH, including running Claude Code. If the Mac Pro's desktop or GPU stack breaks, your session survives, and you can copy and paste output easily.

**Where each step runs:**
- **[Mac Pro]**: a terminal on the Mac Pro (Windows key + Enter on its keyboard)
- **[Windows]**: PowerShell on your Windows PC
- **[Windows, admin]**: PowerShell started with "Run as administrator"

### 3.1.1 [Mac Pro] Find the IP address and your network range

```bash
ip -br addr
```

Find the Ethernet line that is `UP`, for example `enp11s0  UP  192.168.1.50/24`. Write down:
- **The Mac Pro's IP**: `192.168.1.50` in this example
- **Your network range**: the first three numbers plus `.0/24`, here `192.168.1.0/24`

**Reserve the IP on your router** (often called "DHCP reservation" or "static lease"), using the Ethernet MAC address shown by `ip link`. **Why:** the Windows shortcuts below point at this IP, so it must not change.

### 3.1.2 [Mac Pro] Install and start the SSH server

```bash
sudo pacman -S --needed openssh
sudo systemctl enable --now sshd
systemctl status sshd --no-pager      # expect "active (running)"
```

**Open port 22 in the firewall, for your home network only.** Omarchy may already have the `ufw` firewall turned on, which would block SSH. Check, then allow SSH from your LAN (use your range from 3.1.1):

```bash
sudo ufw status
```

- If it says **`Status: active`**:

  ```bash
  sudo ufw allow from 192.168.1.0/24 to any port 22 proto tcp comment 'SSH from LAN'
  ```

- If it says **`inactive`** or `ufw` is not installed, nothing blocks SSH yet. Section 3.2 sets up the firewall fully.

Note the server's fingerprint. You will compare it on first connect:

```bash
ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

### 3.1.3 [Windows] Check the SSH client

Windows 10 and 11 include OpenSSH.

```powershell
ssh -V
```

**Expected:** a version line such as `OpenSSH_for_Windows_9.x`. If the command is not found, install it from **[Windows, admin]**:

```powershell
Add-WindowsCapability -Online -Name OpenSSH.Client~~~~0.0.1.0
```

Then close and reopen PowerShell.

### 3.1.4 [Windows, admin] Give the Mac Pro a name

**Why:** Windows does not know the name `trashcan` on its own. One line in the Windows hosts file makes `trashcan` work everywhere on the PC: SSH, the browser (`http://trashcan:3000`), and API tools. Use the IP from 3.1.1:

```powershell
Add-Content -Path "$env:SystemRoot\System32\drivers\etc\hosts" -Value "`n192.168.1.50`ttrashcan"
```

Back in a normal **[Windows]** PowerShell, check it:

```powershell
Test-NetConnection trashcan -Port 22
```

**Expected:** `TcpTestSucceeded : True`. If it is `False`, check the firewall rule from 3.1.2 and that `sshd` is running.

### 3.1.5 [Windows] First login with a password

```powershell
ssh <your-user>@trashcan
```

Replace `<your-user>` with your Mac Pro username, without the brackets (for example `ssh alex@trashcan`). On first connect, SSH shows the server's fingerprint and asks to continue. **Compare it with the fingerprint from 3.1.2.** If they match, type `yes`, then enter your Mac Pro password. Type `exit` to leave.

**Why compare:** it proves you are talking to your Mac Pro and not something else on the network. You only do this once; Windows remembers it in `known_hosts`.

### 3.1.6 [Windows] Create a dedicated SSH key

**Why:** A key is stronger than a password and lets you connect without typing the password each time. A key used **only for the Mac Pro** keeps this project separate from anything else: if you ever need to cut off access, you remove this one key without affecting other logins.

```powershell
ssh-keygen -t ed25519 -f $env:USERPROFILE\.ssh\id_ed25519_trashcan -C "windows-pc to trashcan"
```

**Set a passphrase** when asked. The agent below means you only type it once.

**If `ssh-keygen` asks "Overwrite (y/n)?", answer `n`.** That means a key with that name already exists. Overwriting it would break every login that uses it (for example GitHub). Using the `-f ...id_ed25519_trashcan` name above avoids touching your existing `id_ed25519`.

**Start the SSH agent** so Windows remembers the unlocked key. In **[Windows, admin]** (one time; makes the agent start with Windows):

```powershell
Get-Service ssh-agent | Set-Service -StartupType Automatic
Start-Service ssh-agent
```

Then in a normal **[Windows]** PowerShell:

```powershell
ssh-add $env:USERPROFILE\.ssh\id_ed25519_trashcan
ssh-add -l          # expect the "windows-pc to trashcan" key in the list
```

The agent keeps the key across Windows reboots, so `ssh-add` is a one-time step.

### 3.1.7 [Windows] Add a shortcut

**Why:** after this, `ssh trashcan` is all you type, and the right key is always used. The keep-alive setting stops idle sessions from being dropped during long builds and downloads.

Create the empty file first, then open it. **Why this order:** if you open a file name with no extension in Notepad, it may save it as `config.txt`, which SSH ignores.

```powershell
New-Item -ItemType Directory -Path $env:USERPROFILE\.ssh -Force | Out-Null
if (-not (Test-Path $env:USERPROFILE\.ssh\config)) { New-Item -ItemType File -Path $env:USERPROFILE\.ssh\config | Out-Null }
notepad $env:USERPROFILE\.ssh\config
```

Paste this, using your Mac Pro username and its IP from 3.1.1, and save. **Type the username plainly, with no `<` or `>` around it.** A template is in `clients/windows/ssh-config.example`.

```
Host trashcan
    HostName 192.168.1.50
    User your-mac-pro-username
    IdentityFile ~/.ssh/id_ed25519_trashcan
    IdentitiesOnly yes
    ServerAliveInterval 60
    ServerAliveCountMax 5
```

| Line | Why |
|---|---|
| `IdentityFile` | Use the dedicated key from 3.1.6 |
| `IdentitiesOnly yes` | Offer only that key to the Mac Pro, not every key Windows knows about |
| `ServerAlive...` | Keep idle sessions open |

**Save it with Notepad, not with PowerShell's `Set-Content` or `>`.** Windows PowerShell 5 can save files as UTF-16, which SSH cannot read.

**Check that SSH reads it:**

```powershell
Get-ChildItem $env:USERPROFILE\.ssh        # a file named exactly "config", no .txt
ssh -G trashcan | Select-String '^(hostname|user|identityfile|identitiesonly) '
```

**Expected:** your IP, your username, `identityfile ~/.ssh/id_ed25519_trashcan` and `identitiesonly yes`. If `hostname` shows `trashcan` instead of the IP, SSH did not find the file; if it is named `config.txt`, rename it with `Rename-Item $env:USERPROFILE\.ssh\config.txt config`.

### 3.1.8 [Windows] Copy the key to the Mac Pro

Windows has no `ssh-copy-id`. Copy the public key file with `scp`, then add it on the Mac Pro. Because of the shortcut from 3.1.7, `trashcan` already carries the username and IP. `tr -d '\r'` removes Windows line endings, which would otherwise make the key line invalid:

```powershell
scp $env:USERPROFILE\.ssh\id_ed25519_trashcan.pub trashcan:/tmp/windows-key.pub
ssh trashcan "mkdir -p ~/.ssh && chmod 700 ~/.ssh && tr -d '\r' < /tmp/windows-key.pub >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys && rm /tmp/windows-key.pub"
```

Both commands ask for the Mac Pro password one last time.

**Test:**

```powershell
ssh trashcan
```

**Expected:** you are logged in with no prompt at all (no password, no passphrase). Type `exit` to come back.

**Troubleshooting:**

| What you see | Cause | Fix |
|---|---|---|
| Asks for the Mac Pro password | The Mac Pro does not have this key, or SSH offered a different key | Run `ssh -v trashcan 2>&1 \| Select-String 'Offering\|Authenticated\|identity file'`. If it offers `id_ed25519` instead of `id_ed25519_trashcan`, fix the config (3.1.7). If it offers the right key, repeat the copy commands above |
| Asks for the key passphrase each time | The key is not in the agent | Run the agent steps in 3.1.6 again, then `ssh-add -l` |
| `remote username contains invalid characters` | `<` or `>` left in the username | Use `trashcan` alone (the config has the user), or `name@trashcan` with no brackets |

### 3.1.9 [Mac Pro] Turn off password login

**Why:** with key login working, passwords are no longer needed over the network. This removes password guessing as a risk.

**Keep your current SSH session open** while you do this, so a mistake cannot lock you out.

First confirm the main config reads the drop-in folder:

```bash
grep -i '^Include' /etc/ssh/sshd_config      # expect: Include /etc/ssh/sshd_config.d/*.conf
```

Then add the drop-in and check it before restarting:

```bash
sudo install -m 0644 ~/trashcan-ai/config/ssh/10-trashcan.conf /etc/ssh/sshd_config.d/10-trashcan.conf
sudo sshd -t && echo "config OK"
sudo systemctl restart sshd
```

The file (`config/ssh/10-trashcan.conf`) turns off password and root login. **Test from a second [Windows] PowerShell window:** `ssh trashcan` must still work. Only then close the first session.

**If the `grep` shows no Include line:** do not install the drop-in. Tell Claude or check the Omarchy docs first.

**Undo:** `sudo rm /etc/ssh/sshd_config.d/10-trashcan.conf && sudo systemctl restart sshd`. Password login works again.

### 3.1.10 [Mac Pro] tmux, so long jobs survive a disconnect

**Why:** if your Windows PC sleeps or Wi-Fi drops, a plain SSH session ends and stops whatever was running in it, such as a 20-minute build or a 22 GB download. `tmux` keeps the session running on the Mac Pro, and you reattach later.

```bash
sudo pacman -S --needed tmux
```

**How to use it** (after `ssh trashcan`). You run tmux on the Mac Pro from your SSH window; nothing has to be typed at the Mac Pro itself.

Omarchy ships its own tmux settings, which differ from standard tmux. Its **prefix** key is **Ctrl+Space** (Ctrl+B also works as a fallback). For a "prefix" shortcut, press Ctrl+Space, let go of both keys, then press the next key.

| Action | Keys (Omarchy) | Typed command (always works) |
|---|---|---|
| Start or reattach to a session called "main" | | `tmux new -A -s main` |
| Split into left and right halves | Ctrl+Space, then **v** | `tmux split-window -h` |
| Split into top and bottom halves | Ctrl+Space, then **h** | `tmux split-window -v` |
| Move to the left / right half | **Ctrl+Alt+Left** / **Ctrl+Alt+Right** (no prefix) | `tmux select-pane -L` / `tmux select-pane -R` |
| Close the current half | Ctrl+Space, then **x** | `exit` |
| Scroll back through output | Ctrl+Space, then **[**, then arrows or PageUp; **q** to stop | |
| Detach and leave it running | Ctrl+Space, then **d** | `tmux detach` |
| List sessions | | `tmux ls` |

The standard tmux split key (prefix then `%`) does **not** work with Omarchy's settings. To see the exact keys on your machine: `tmux list-keys | grep -E 'split-window|select-pane'`.

**Windows caution:** some Intel graphics drivers rotate the Windows screen on Ctrl+Alt+arrow. If that happens, press Ctrl+Alt+Up to fix the screen and use the typed `tmux select-pane` commands instead.

You can tell you are inside tmux by the status bar (it shows the session name, for example `stress` or `main`).

**Tip:** use **Windows Terminal** (installed with Windows 11, free in the Microsoft Store for Windows 10) instead of the old PowerShell window. It handles colors, copy and paste, and resizing much better, which matters for Claude Code and `watch sensors`.

---

## 3.2 Firewall

**Why:** The model API and Open WebUI will listen on your network. Only your home network should reach them.

**[Mac Pro]** (or over `ssh trashcan`). Check what is already there:

```bash
sudo ufw status verbose
```

If `ufw` is not installed: `sudo pacman -S --needed ufw && sudo systemctl enable --now ufw`.

Allow SSH, the model API, the embedding API and Open WebUI from your home network only. Use your network range from 3.1.1. The SSH rule may already exist from 3.1.2; `ufw` skips duplicates.

```bash
LAN=192.168.1.0/24
sudo ufw default deny incoming
sudo ufw allow from $LAN to any port 22 proto tcp comment 'SSH from LAN'
sudo ufw allow from $LAN to any port 8080 proto tcp comment 'llama-server chat'
sudo ufw allow from $LAN to any port 8081 proto tcp comment 'llama-server embeddings'
sudo ufw allow from $LAN to any port 3000 proto tcp comment 'Open WebUI'
sudo ufw enable
sudo ufw status numbered
```

**If you are connected over SSH while doing this,** the SSH rule above is what keeps your session alive. Add it before `ufw enable`, as shown.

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
| GPU power level | `auto` | Lets the D700s clock down when idle. Measured 2026-12-19: idle system power 70 W with `auto` vs 152 W with `high`, `code` speed unchanged, `quality` writing about 6% slower (decision D13). Set `GPU_LEVEL=high` in the script for maximum `quality` speed |
| Fan floor at boot | 1300 RPM (fan range 790 to 1900) | The Mac Pro has one fan for the whole thermal core. A higher floor keeps temperatures steady. From 3.4.1 on, the fan service raises it with temperature |

**Trade-off:** The fan floor and performance governor add some heat and noise at idle. That is acceptable because the machine only runs when you are using it. To soften it, lower `FAN_MIN`.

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
cat /sys/class/drm/card*/device/power_dpm_force_performance_level   # auto
cat /sys/devices/platform/applesmc.768/hwmon/hwmon*/fan1_min   # 1300
```

---

### 3.4.1 Temperature-based fan service

**Why:** the first stress test (2026-12-09) showed that this Mac's own fan controller (the SMC) did **not** speed the fan up: the hottest core reached 83 C and the fan stayed at 1300 RPM for 10 minutes. The CPU and both GPUs share one heatsink and one fan, so the quality tier (CPU and GPUs busy together) would run hotter still. See `docs/decisions.md` D9.

**What it does** (`config/system/trashcan-fan.sh`, every 5 seconds):

| Hottest CPU core or GPU | Fan floor |
|---|---|
| 60 C or below | 1300 RPM |
| 60 to 85 C | Rises in a straight line, for example 72 C gives about 1590 RPM |
| 85 C or above | 1900 RPM (the fan's maximum) |

- It only sets the fan's **minimum**. The SMC stays in automatic control and can still go faster.
- It speeds up at once and slows down gradually (50 RPM per check), so the fan does not pulse.
- If it cannot read any temperature for 15 seconds, it sets the floor to full speed.
- If the service crashes, the fan keeps its last floor. A clean stop puts the floor back to 1300.

Install and start it:

```bash
cd ~/trashcan-ai && git pull
omarchy snapshot create
sudo install -m 0755 config/system/trashcan-fan.sh /usr/local/sbin/trashcan-fan.sh
sudo install -m 0644 config/systemd/trashcan-fan.service /etc/systemd/system/trashcan-fan.service
sudo systemctl daemon-reload
sudo systemctl enable --now trashcan-fan.service
systemctl status trashcan-fan --no-pager
```

**Expected:** `active (running)` and a log line such as `trashcan-fan: using /sys/devices/platform/applesmc.768/hwmon/hwmon2/fan1_min; floor 1300-1900 RPM for 60-85 C`.

**Watch what it does:** `journalctl -u trashcan-fan -f` shows a line each time the floor changes by 100 RPM or more. Ctrl+C to stop watching.

**Adjust:** the numbers are settings at the top of the script (`MIN_RPM`, `MAX_RPM`, `T_LOW`, `T_HIGH`). Change them in the repo copy, reinstall with the `install` line above, then `sudo systemctl restart trashcan-fan`, and note the change in `docs/decisions.md`.

**Undo:** `sudo systemctl disable --now trashcan-fan` (the floor returns to 1300).

---

## 3.5 Stress test

**Why:** Find thermal problems now, with no model involved, rather than in the middle of a long generation. A 2013 Mac Pro may have 10+ year old thermal paste. This test also proves the fan service from 3.4.1 works.

All of this runs in your SSH window from Windows.

1. Install the load tool and start a tmux session:

   ```bash
   sudo pacman -S --needed stress-ng
   tmux new -A -s stress
   ```

2. Split the screen: **Ctrl+Space, then v** (or type `tmux split-window -h`). You are now in the right half.

3. Go to the left half (**Ctrl+Alt+Left**, or `tmux select-pane -L`) and start a live view:

   ```bash
   watch -n 2 sensors
   ```

4. Go to the right half (**Ctrl+Alt+Right**, or `tmux select-pane -R`) and paste this as one line. It logs `sensors` every 5 seconds to `~/stress-temps.log` while loading all 24 threads for 10 minutes:

   ```bash
   LOG=~/stress-temps.log; : > $LOG; (while true; do sensors >> $LOG; sleep 5; done) & LOGGER=$!; stress-ng --cpu 24 --timeout 600 --metrics-brief; kill $LOGGER
   ```

5. When the prompt comes back, print the peaks:

   ```bash
   echo "CPU package peak: $(grep 'Package id 0' ~/stress-temps.log | sed -E 's/^[^+]*\+([0-9.]+).*/\1/' | sort -n | tail -1) C"
   echo "Hottest core peak: $(grep '^Core' ~/stress-temps.log | sed -E 's/^[^+]*\+([0-9.]+).*/\1/' | sort -n | tail -1) C"
   echo "GPU edge peak: $(grep '^edge' ~/stress-temps.log | sed -E 's/^[^+]*\+([0-9.]+).*/\1/' | sort -n | tail -1) C"
   echo "Fan peak: $(grep '^Main' ~/stress-temps.log | awk '{print $3}' | sort -n | tail -1) RPM"
   ```

6. Clean up: Ctrl+C in the left half, then `exit` in both halves.

**Pass:** CPU temperatures level off (typically under about 85 C), and the **fan peak is clearly above 1300 RPM**, which shows the fan service responded. **Fail:** temperatures keep climbing toward 95 C or more, the machine shuts down, or the fan stays at 1300 (check `systemctl status trashcan-fan`). For heat problems, stop and look at cleaning the heatsink and fan or replacing the thermal paste before going further.

Record the four peak values in `docs/hardware.md`.

GPU stress comes later with the benchmarks (Phase 7).

---

## 3.6 Claude Code on the Mac Pro (optional, recommended)

**Why:** From Phase 4 on, most work is building, benchmarking and editing config, which an agent that can run commands handles well. The repo's `CLAUDE.md` gives it the hardware limits and safety rules.

1. Check whether it is already available: `command -v claude`. Omarchy's agents panel can set it up; otherwise install it following Anthropic's Claude Code documentation.
2. Work over SSH from Windows Terminal, inside tmux so the session survives if Windows sleeps:

   ```powershell
   ssh trashcan
   ```

   then on the Mac Pro:

   ```bash
   tmux new -A -s claude
   cd ~/trashcan-ai
   claude
   ```

   The first time, Claude Code asks you to sign in. It shows a link: open it in the browser on your Windows PC, sign in, and paste the code back into the SSH window if asked.

3. Keep permission prompts on. Do not run it in skip-permissions mode on this machine.
4. To leave Claude Code running and disconnect: Ctrl+Space, then d (or type `tmux detach`). Reattach later with `ssh trashcan` then `tmux new -A -s claude`.

---

## 3.7 Commit

Record that Phase 3 is done in the README status table and commit:

```bash
cd ~/trashcan-ai
git add -A && git commit -m "Phase 3 complete: SSH, firewall, sleep disabled, tuning service" && git push
```

---

## Exit criteria

- [ ] IP reserved on the router; `trashcan` in the Windows hosts file
- [ ] `ssh trashcan` from Windows logs in with the dedicated key, no password or passphrase prompt
- [ ] Password and root login over SSH turned off; a second session still works
- [ ] `tmux` installed
- [ ] Firewall active, only LAN allowed on 22, 8080, 8081, 3000
- [ ] Sleep targets masked
- [ ] `trashcan-tune.service` active, all four settings confirmed
- [ ] `trashcan-fan.service` active
- [ ] 10-minute CPU stress test passes, with the fan rising above 1300 RPM

Next: [Phase 4: Build llama.cpp](04-build-llama-cpp.md)
