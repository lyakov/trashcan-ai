# Phase 8: Operations runbook

**Goal:** Day-to-day use, safe updates, rollback, and fixes for the problems most likely to come up.

---

## 8.1 Daily use

| Step | What to do |
|---|---|
| Power on | Press the power button, type the disk passphrase at the boot splash on the Mac Pro's own keyboard (this cannot be done over SSH, because SSH only starts after the disk is unlocked). The model servers, tuning service and Open WebUI start on their own, even before you log in to the desktop |
| Check it is ready | From Windows: open `http://trashcan:3000`, or `ssh trashcan systemctl is-active llama-server llama-embed` |
| Use | Browser (Open WebUI), `ask`, agent tools |
| Power off | From Windows: `ssh -t trashcan sudo systemctl poweroff` (`-t` lets sudo ask for your password). On the Mac Pro: `systemctl poweroff` or the Omarchy menu. Sleep is disabled on purpose |

**First request after boot is slow** because the model has to load from disk into memory (seconds for `code`, up to a minute or more for `quality`). Later requests to the same tier are fast. Switching tiers unloads one model and loads the other.

---

## 8.2 Updating Omarchy and Arch

**Risk:** The GPU stack (kernel, Mesa, `vulkan-radeon`) changes with updates, and GCN 1.0 is old hardware that gets less testing. Most updates are fine; the routine below catches the rare bad one quickly.

1. `omarchy snapshot create` (Omarchy also snapshots during its own update, but an explicit one is labeled and easy to find).
2. Update: `omarchy update` (or the Omarchy menu > Update).
3. Reboot.
4. Run the health check:

   ```bash
   cd ~/trashcan-ai && ./scripts/verify-gpu.sh
   ask -m fast "ping"
   ```

5. **PASS:** done. **FAIL:** roll back (8.3).

Update every few weeks rather than daily. Small, frequent jumps are easier to diagnose than a large one after months.

---

## 8.3 Rolling back the system

1. Reboot and choose the snapshot from the boot menu (Omarchy lists snapshots there). Check once, soon after install, that you can see the snapshot list in the boot menu, so you know where it is before you need it.
2. If the snapshot works, make it permanent with `omarchy snapshot restore` and follow its prompts.
3. Record what broke (package versions from `pacman -Q linux mesa vulkan-radeon`) in `docs/decisions.md`.

**Last resort, temporary:** hold the GPU stack at the working versions by adding them to `IgnorePkg` in `/etc/pacman.conf`:

```
IgnorePkg = linux mesa vulkan-radeon
```

Arch does not support partial upgrades long term. Remove this line once a fixed version is out, and check `verify-gpu.sh` again.

---

## 8.4 Upgrading llama.cpp

llama.cpp moves fast. Upgrade when you want a new model architecture or a known fix, not on a schedule.

```bash
cd ~/trashcan-ai
LLAMA_REF=<new-tag> ./scripts/build-llama.sh     # builds in ~/src/llama.cpp
sudo systemctl stop llama-server
./scripts/bench.sh code                          # compare with docs/benchmarks.md
./scripts/install-llama.sh                       # keeps the old version in /opt/llama.cpp.prev
sudo systemctl start llama-server
```

**Rollback:**

```bash
sudo systemctl stop llama-server llama-embed
sudo rm -rf /opt/llama.cpp && sudo mv /opt/llama.cpp.prev /opt/llama.cpp
sudo systemctl start llama-server llama-embed
git checkout -- config/llama/PINNED
```

Commit `config/llama/PINNED` only after the new version passes.

---

## 8.5 Changing a model

1. Download the new file (add an entry to `scripts/download-models.sh`, then run it), which re-points the tier link, for example `/srv/llm/models/code.gguf`.
2. `sudo systemctl restart llama-server`.
3. Benchmark the tier and record the change in `docs/decisions.md`.

The old file stays in its folder under `/srv/llm/models/` until you delete it, so switching back is just re-pointing the link with `ln -sfn`.

---

## 8.6 Backups

| What | Where it lives | Backup |
|---|---|---|
| Configs, scripts, docs | This repo | GitHub (push after every change) |
| Open WebUI chats, users, settings, uploaded documents | Podman volume `open-webui` | Export it and copy it to Windows (below) |
| Models | `/srv/llm/models` | Not needed; re-download with `scripts/download-models.sh` |
| API key | `/etc/trashcan/api-keys` | Not needed; generate a new one and update clients |
| Disk passphrase | Your head and a safe place | Losing it means reinstalling |

### Back up Open WebUI

**Why stop it first:** Open WebUI keeps its data in a database file. Copying it while Open WebUI is writing can give a damaged copy. Stopping it takes a few seconds.

**[Mac Pro]**

```bash
mkdir -p ~/backups
systemctl --user stop open-webui
podman volume export open-webui > ~/backups/openwebui-$(date +%F).tar
systemctl --user start open-webui
ls -lh ~/backups/
```

**[Windows]** copy it off the Mac Pro:

```powershell
mkdir $env:USERPROFILE\Documents\trashcan-backups -Force
scp "trashcan:backups/openwebui-*.tar" $env:USERPROFILE\Documents\trashcan-backups\
```

**When:** after setting up Open WebUI, after adding important documents, and before any big change (Open WebUI image update, reinstall). Keep the last few files; delete older ones on both machines.

### Restore Open WebUI

Only if its data is lost or damaged. This **replaces** everything in Open WebUI with the backup.

```bash
systemctl --user stop open-webui
podman volume rm open-webui
podman volume create open-webui
podman volume import open-webui ~/backups/openwebui-YYYY-MM-DD.tar
systemctl --user start open-webui
```

Then log in at `http://trashcan:3000` and check that your chats are back.

---

## 8.7 Troubleshooting

| Symptom | Likely cause | Check / fix |
|---|---|---|
| `Illegal instruction` | Binary built for AVX2 | Rebuild with `scripts/build-llama.sh` on the Mac Pro itself |
| Only one Vulkan device | One GPU fell back to `radeon`, or Mesa regression | `./scripts/verify-gpu.sh`; Phase 2.6; or roll back (8.3) |
| `ErrorOutOfDeviceMemory` / allocation failed | Context too large for 6 GB per card | Lower `ctx-size` for that tier in `models.ini` |
| Desktop freezes during generation | Too many CPU threads on a GPU tier | Keep `threads = 2` for `fast` and `code` |
| Very slow first answer in Open WebUI | Model loading, or a long prompt (RAG, agent) | Expected; see 8.1 and Phase 6.3 |
| Open WebUI shows no models | Wrong URL or key, or server down | `systemctl status llama-server`; Admin Panel > Connections |
| Services did not start after boot | Tuning or server unit failed | `systemctl --failed`, `journalctl -b -u llama-server` |
| Fan loud at idle | Fan floor, fan service thresholds, GPU `high` setting | Raise `T_LOW` in `config/system/trashcan-fan.sh` (reinstall, restart `trashcan-fan`); lower `FAN_MIN` in the tune script; or remove the GPU line |
| Fan stays at 1300 under load | `trashcan-fan` not running | `systemctl status trashcan-fan`, `journalctl -u trashcan-fan` |
| Temperatures climbing past 95 C | Dust or old thermal paste | Stop, clean the core and fan, consider re-pasting |
