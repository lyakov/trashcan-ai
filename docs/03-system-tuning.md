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

**How to use it** (after `ssh trashcan`):

| Action | Keys / command |
|---|---|
| Start or reattach to your main session | `tmux new -A -s main` |
| Detach and leave it running | Ctrl+B, then D |
| Split the window in two (side by side) | Ctrl+B, then % |
| Move between the two halves | Ctrl+B, then an arrow key |
| List sessions | `tmux ls` |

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
tmux new -A -s main
# Left half: watch temperatures and fan
watch -n 2 sensors
# Ctrl+B then % to split, then in the right half: load all 24 threads for 10 minutes
stress-ng --cpu 24 --timeout 600
```

**Pass:** CPU temperatures level off (typically under about 85 C) and the fan ramps up smoothly. **Fail:** temperatures keep climbing toward 95 C or more, or the machine shuts down. In that case stop and look at cleaning the heatsink and fan or replacing the thermal paste before going further.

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
4. To leave Claude Code running and disconnect: Ctrl+B, then D. Reattach later with `ssh trashcan` then `tmux new -A -s claude`.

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
- [ ] 10-minute CPU stress test passes

Next: [Phase 4: Build llama.cpp](04-build-llama-cpp.md)
