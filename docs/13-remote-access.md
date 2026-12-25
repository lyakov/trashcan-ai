# Phase 13: Remote access with Tailscale

**Goal:** Reach the Mac Pro from anywhere (a laptop and an iPhone away from home) for SSH, Open WebUI and the dashboard, without opening any port on the home router.

**Decision:** D22 in [decisions.md](decisions.md).

## 13.1 How it works

Tailscale puts your own devices on one private network (a "tailnet"). Each device gets an address that starts with `100.` and a name such as `trashcan` (MagicDNS). Traffic between devices is encrypted end to end with WireGuard. Only devices signed in to your Tailscale account can join.

| Device | Role | Reaches |
|---|---|---|
| Mac Pro (`trashcan`) | Server | |
| Home Windows PC | Client (also on the home network) | SSH as before |
| Travel laptop (Windows 11) | Client | SSH, Open WebUI, dashboard |
| iPhone | Client | SSH (Termius), Open WebUI and dashboard (Safari) |

**What is reachable over Tailscale:** port 22 (SSH), 3000 (Open WebUI), 8090 (dashboard). The model API (8080) and embeddings (8081) stay home-network only; Open WebUI reaches the model inside the Mac Pro.

**What does not change:** the SSH server settings (key login only, no passwords, no root), the home-network firewall rules, the router.

## 13.2 The limit you must know

The disk is LUKS-encrypted. After a reboot or a power cut, the passphrase must be typed on the Mac Pro's own keyboard. **Until then the machine is off the network and no remote tool can reach it.**

While away:

- Do not reboot. Do not run `pacman -Syu` (a kernel update needs a reboot).
- Run long jobs inside `tmux`.
- If the Mac Pro does not answer, check its "last seen" time on the Tailscale web page (Machines). Offline means it lost power or rebooted, and it waits for you at home.

Remote unlock (an SSH server in the early boot stage) is possible but changes the boot image and needs another always-on device on the home network. It is deferred (see D22).

## 13.3 [Mac Pro] Install and join

Snapshot first (rule 1):

```bash
omarchy snapshot create
sudo pacman -S --needed tailscale
sudo systemctl enable --now tailscaled
sudo tailscale up --hostname=trashcan --accept-dns=false
```

`tailscale up` prints a login link; open it in a browser signed in to your Tailscale account and approve the device. `--accept-dns=false` leaves the Mac Pro's own DNS settings alone; it does not need Tailscale names, the other devices do.

**Verify:** `tailscale status` lists `trashcan`; `tailscale ip -4` prints a `100.` address.

## 13.4 [Tailscale web page] Keep it signed in

1. **Machines**, `trashcan`, `...`, **Disable key expiry**. Without this the Mac Pro's Tailscale login expires after a few months and it drops off the tailnet.
2. **DNS**: MagicDNS on (default).

**Verify:** `trashcan` shows "Expiry disabled". Do the same for every device you travel with.

## 13.5 [Mac Pro] Firewall

```bash
sudo ufw allow in on tailscale0 to any port 22 proto tcp comment 'SSH over Tailscale'
sudo ufw allow in on tailscale0 to any port 3000 proto tcp comment 'Open WebUI over Tailscale'
sudo ufw allow in on tailscale0 to any port 8090 proto tcp comment 'Dashboard over Tailscale'
sudo ufw status numbered
```

**Why:** Tailscale traffic arrives on the `tailscale0` interface. These rules let in the three services on that interface only.

**Verify:** three rules `on tailscale0` (plus their v6 copies), home-network rules unchanged.

**Undo:** `sudo ufw status numbered`, then `sudo ufw delete N` for each rule, highest number first.

## 13.6 [Laptop, Windows 11] Tailscale and SSH key

Each device gets its own SSH key, so one device can be removed without touching the others. Password login is off, so the public key is sent with Tailscale's file sending (Taildrop). A public key is not secret.

1. Install and sign in: `winget install --id Tailscale.Tailscale -e`, then sign in from the tray icon.
   **Verify:** `Test-NetConnection trashcan -Port 22` gives `TcpTestSucceeded : True` over `InterfaceAlias : Tailscale`.
2. Key and agent (as in 3.1.6), with a device name in the comment:
   ```powershell
   ssh-keygen -t ed25519 -f $env:USERPROFILE\.ssh\id_ed25519_trashcan -C "pa-laptop to trashcan"
   ssh-add $env:USERPROFILE\.ssh\id_ed25519_trashcan
   ```
3. `~/.ssh/config` (edit with Notepad), using the Tailscale name so it works at home and away:
   ```
   Host trashcan
       HostName trashcan
       User your-mac-pro-username
       IdentityFile ~/.ssh/id_ed25519_trashcan
       IdentitiesOnly yes
       ServerAliveInterval 30
       ServerAliveCountMax 6
   ```
4. Send the public key: `tailscale file cp $env:USERPROFILE\.ssh\id_ed25519_trashcan.pub trashcan:`
5. **[Mac Pro]** add it:
   ```bash
   mkdir -p /tmp/taildrop && sudo tailscale file get --wait /tmp/taildrop/
   sudo cat /tmp/taildrop/* | tr -d '\r' | grep '^ssh-ed25519 ' | head -n 1 >> ~/.ssh/authorized_keys
   sudo rm -r /tmp/taildrop
   tail -n 3 ~/.ssh/authorized_keys | cut -c1-30,80-
   ```
   The received file belongs to root, so it is read and removed with `sudo`. Only the first `ssh-ed25519` line is taken, so stray text cannot break the key list.
6. **Verify:** `ssh trashcan` from the laptop logs in with no password. On first connect, compare the fingerprint with `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` on the Mac Pro.

## 13.7 [iPhone] Tailscale, Safari, Termius

1. **Tailscale app:** update, open, switch on, allow the VPN profile.
   **Verify:** `iphone` shows "Connected" on the Tailscale web page.
2. **Safari:** `http://trashcan:8090` (dashboard) and `http://trashcan:3000` (Open WebUI). Share, Add to Home Screen for each.
3. **Termius key:** Keychain, **+**, Generate Key, ED25519, name `iphone to trashcan`.
4. **Copy the public key:** in Keychain, press and hold the key, **Edit**, then select all in the **Public key** field (starts with `ssh-ed25519`) and copy. Do not use **Share** in that menu, and never copy the Private key field. Tapping the key opens "Export to host", which needs password login and does not work here.
5. **Get it to the Mac Pro by email:** sharing from Notes to Tailscale sends an iCloud link, not the text, so it does not work. Email the line to yourself, copy it on the home PC, and add it in the SSH session:
   ```bash
   echo 'ssh-ed25519 AAAA...rest-of-line... iphone to trashcan' >> ~/.ssh/authorized_keys
   ```
6. **Termius host:** the Username field only picks saved identities, so first Keychain, **+**, New Identity: username `alex`, key `iphone to trashcan`, no password. Then Hosts, **+**, New Host: hostname `trashcan`, username: pick that identity.
7. **Verify:** connecting gives the `❯` prompt; accept the fingerprint only if it matches the Mac Pro's (13.6 step 6).

## 13.8 Test from outside the house

Do this before leaving:

1. iPhone with Wi-Fi off (cellular only): Termius connects, both Safari pages load.
2. Laptop on the iPhone's hotspot: `ssh trashcan` works, both pages load in the browser.

**Verify:** all of the above work. If they work at home but not on cellular, check that the Tailscale app is switched on.

## 13.9 Removing a device

Lost or replaced device:

1. Tailscale web page, Machines, the device, `...`, **Remove**.
2. **[Mac Pro]** delete its line from `~/.ssh/authorized_keys` (each line ends with the device name).

## 13.10 Checklist

- [x] `tailscale status` on the Mac Pro lists every device
- [x] Key expiry disabled for the Mac Pro and every travel device
- [x] Three `on tailscale0` firewall rules, home rules unchanged
- [x] Laptop: `ssh trashcan` with no password, over Tailscale
- [x] iPhone: Termius login, dashboard and Open WebUI in Safari
- [x] Cellular and hotspot tests passed
