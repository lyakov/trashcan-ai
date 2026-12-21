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

1. `omarchy snapshot create`, then `omarchy snapshot list` and note the new number. Omarchy also snapshots during its own update; either one is a good way back.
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

Checked on this machine on 2026-12-19 (Omarchy 4.6.1, snapper, systemd-boot).

### What a snapshot covers, and what a rollback removes

The disk has separate areas (btrfs subvolumes). Snapshots are taken of the root area `/` only:

| Area | Contains | Rolled back? |
|---|---|---|
| `/` | The system and everything under `/etc`, `/opt`, `/srv`, `/usr`, `/var/lib`: packages, the `llama` user, `/opt/llama.cpp`, **the models in `/srv/llm/models`**, `/etc/trashcan` (presets, **API key**), all our systemd units and scripts, SSH server settings, firewall rules, masked sleep targets | **Yes** |
| `/home` | Your files: this repo, `~/src/llama.cpp`, `~/.config` (client key file, OpenCode), Open WebUI data, SSH keys | No |
| `/var/log`, pacman package cache | Logs, downloaded packages | No |

**So:** rolling back to the snapshot taken just before a change undoes only that change. Rolling back further undoes **everything set up since**, including model downloads and the API key, while files in `/home` stay as they are now. After a far rollback, the API key in `~/.config/trashcan/env` may no longer match the server's.

**Rule:** take a snapshot right before each risky change, and roll back to that one.

**Only 5 snapshots are kept** (`NUMBER_LIMIT = 5`, no timed snapshots). Each new snapshot deletes the oldest, so make one before every risky change and don't count on old ones.

### Roll back while the machine still starts (over SSH)

```bash
omarchy snapshot list                 # find the number, by date
omarchy snapshot boot N               # start from snapshot N to test it (not permanent)
```

After it restarts: type the disk passphrase at the Mac Pro, reconnect, run `./scripts/verify-gpu.sh`. If it passes:

```bash
omarchy snapshot restore N            # make snapshot N the permanent system
```

Changed your mind before restarting? `omarchy snapshot restore --cancel`.

### Roll back when the machine no longer starts normally

The boot menu has an entry for every snapshot, named like `Omarchy.Snapshots.5-----2026-12-18-21-46-57`. Open the boot menu while the Mac Pro starts (after the Apple chime, before the passphrase prompt; with systemd-boot this is usually done by pressing **Space** repeatedly), choose the snapshot, enter the passphrase, then run `omarchy snapshot restore N` as above.

**Check once while nothing is broken** that you can reach this menu, so you know the key before you need it.

### After a rollback

1. `./scripts/verify-gpu.sh` must print `RESULT: PASS`.
2. If the rollback went back past a phase, redo that phase's install steps from the repo (everything needed is in `config/` and `docs/`).
3. Record what broke (`pacman -Q linux mesa vulkan-radeon`) in `docs/decisions.md`.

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

---

## 8.8 Telemetry dashboard

A live view of power, temperatures, fan, memory, GPUs, the loaded model and its speed, with 24 hours of history. Web page at **http://trashcan:8090** and the same numbers in the terminal with `trashcan-top`. Decision D12.

| Part | File | Runs as | Does |
|---|---|---|---|
| Sensor helper | `dashboard/sensord.py` -> `/opt/trashcan/` | root, **no network** | Every 2 s reads Apple SMC power, RAPL and `radeontop` GPU busy %, writes `/run/trashcan/sensors.json` |
| Dashboard | `dashboard/dash.py` -> `/opt/trashcan/` | throwaway unprivileged account (`DynamicUser`), port 8090 | Adds CPU, memory, GPU, fan, services and model data; keeps 24 h of charts and 90 days of finished requests (SQLite, `storage.py`, Phase 12.1) in `/var/lib/trashcan-dash`; serves the page and `/api/now`, `/api/history`, `/api/requests`, `/api/summary` |
| Terminal view | `dashboard/trashcan-top` -> `/usr/local/bin/` | you | Same numbers in SSH, refreshed every 2 s |

**Good to know:**
- **Power is the SMC's own estimate**, not a wall-meter reading. "System" is SMC key `PSTR`; GPUs `PGTR`; CPU `PCPT`; memory `PMTR`.
- **GPU busy %** comes from `radeontop`, because these GPUs do not support the normal `gpu_busy_percent` file.
- **The dashboard never makes a model load.** It only asks llama-server about the model that is already loaded (asking about another one can load it).
- **Model speed comes from `/slots`**, not `/metrics`: the `/metrics` token counters only move when a request finishes, and its averages reset every time they are read. The model card shows the phase (reading prompt, writing), reading progress (for example 2400 / 5360 tokens), live speeds, and the averages of the last finished request.

### Additions (2026-12-20)

| Where | Shows | Comes from |
|---|---|---|
| Model card, under the name | The preset in one line, for example "ctx 16k · layer split · experts in RAM · MTP 2 · thinking on" | `/etc/trashcan/models.ini` |
| Model card, "Context used" | Tokens in use out of the context size, with a bar that turns amber at 80% and red at 95%. Between requests it shows the last request | `/slots` (prompt tokens plus tokens written; `n_ctx`) |
| Model card, "MTP drafts accepted" | Share of drafted tokens the model kept; only for presets with MTP | llama-server log |
| Memory card, "Models held in RAM" | Share of each model's files in the page cache. Near 100%: a switch takes seconds; near 0%: it reads from the SSD | `fincore` (util-linux), run by the sensor helper |
| Recent requests (new card) | The last 20 requests with exact final counts: prompt, from cache, written, read and write speed, server time, context used, and **result**: done, "cut off: token limit" or "cut off: context full". Appears up to 20 s after a request ends | The end-of-request lines in llama-server's log (read by the sensor helper); the limits come from `/slots` while the request runs |
| Temperature chart | Fan in RPM on its own right axis (the Load chart no longer shows a scaled fan line) | Fan sensor |

The sensor helper reads llama-server's log every 20 s and keeps only numbers (draft acceptance, per-request token counts and times). A KV cache size row was planned but dropped: at the server's normal log level llama.cpp does not log the KV cache size (checked 2026-12-20), and turning up the log detail for one number was not worth the noise. The first version of the request log sampled `/slots` every 2 s and missed the end of requests sent back to back (shown as "done?"); the log lines are exact. The dashboard's `/slots` reading also returns the current prompt text, because llama.cpp has no option to leave it out; the dashboard uses only the counters and never stores or forwards the text.

### Update after a change to the dashboard code

```bash
cd ~/trashcan-ai && git pull
sudo install -m 0755 dashboard/sensord.py dashboard/dash.py dashboard/storage.py /opt/trashcan/
sudo install -m 0755 dashboard/trashcan-top /usr/local/bin/trashcan-top
sudo systemctl restart trashcan-sensord trashcan-dash
```

History is kept across the restart (charts saved to `/var/lib/trashcan-dash` every 5 minutes and on stop; finished requests are written to SQLite as they arrive, and a request seen again after a restart is not stored twice).

### Request history (Phase 12.1)

Every finished request is stored for 90 days: model, token counts, speeds, server time, context used, how it ended, and the energy the whole machine used during it (from the 2 s SMC power samples; empty when samples are missing, for example for requests from before the dashboard started). No prompt or answer text is stored.

```bash
sudo pacman -S --needed sqlite        # the sqlite3 command, to read the file
sudo sqlite3 -header -column /var/lib/trashcan-dash/history.sqlite \
  "select datetime(end,'unixepoch','localtime') ended, model, written, write_tps, secs, round(wh,1) wh, result
   from requests order by end desc limit 20"
sudo sqlite3 -csv -header /var/lib/trashcan-dash/history.sqlite "select * from requests" > ~/requests.csv
curl -s 'localhost:8090/api/summary?days=7' | jq '.models'
```

### Benchmark comparison (Phase 12.2)

`bench.sh` and `notes-pipeline.sh` save every result as one JSON line in `docs/benchmarks.jsonl` (numbers and settings only; for server tests, the preset as installed at the time). The dashboard cannot read home folders, so `scripts/bench_record.py` also copies the file to `/srv/trashcan-bench/`. One-time setup:

```bash
sudo install -d -o "$USER" -m 0755 /srv/trashcan-bench
python3 -I scripts/bench_record.py sync          # after any git pull that brought new results
```

On the page, "Benchmark comparison" lists the results of one test (for example `read 4k prompt` or `notes pipeline, meeting`). Pick a row as the base; every other row shows its speed against it (for seconds: base time divided by this time) and which settings differ. Results imported from `docs/benchmarks.md` have no settings recorded and are marked "md".

The page also shows the energy per request, a 7-day summary per model, how old each data source is (sensors, request log, model server; amber when stale), and, while a model writes, the time to its token limit or a full context at the request's speed so far. The model may finish earlier.
- The page works without internet and has no login. The firewall keeps it inside your home network; it shows no secrets.

### Install

```bash
cd ~/trashcan-ai && git pull
omarchy snapshot create
python3 --version                      # any 3.10 or newer
sudo pacman -S --needed radeontop
sudo install -d -m 0755 /opt/trashcan
sudo install -m 0755 dashboard/sensord.py dashboard/dash.py dashboard/storage.py /opt/trashcan/
sudo install -m 0755 dashboard/trashcan-top /usr/local/bin/trashcan-top
sudo install -m 0644 config/systemd/trashcan-sensord.service config/systemd/trashcan-dash.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now trashcan-sensord trashcan-dash
LAN=192.168.1.0/24    # your network range from Phase 3.1.1
sudo ufw allow from $LAN to any port 8090 proto tcp comment 'TrashCan dashboard'
```

### Verify

```bash
systemctl is-active trashcan-sensord trashcan-dash        # two lines: active
journalctl -u trashcan-sensord -n 5 --no-pager           # expect "found 8 of 8 power keys"
command -v fincore                                       # /usr/bin/fincore (util-linux), for "Models held in RAM"
jq '.llm.page_cache' /run/trashcan/sensors.json          # one entry per model, after about 20 s
jq . /run/trashcan/sensors.json                          # smc_watts with system, gpu_total, cpu_package ...
curl -s localhost:8090/api/now | jq '.power, .models.loaded'
trashcan-top                                             # Ctrl+C to quit
```

From Windows: open **http://trashcan:8090**. Then send a `quality` question (Open WebUI or `ask -m quality`) and watch power, CPU, GPU busy and "Writing now" rise. History charts fill in over time (one point every 10 s).

### Undo

```bash
sudo systemctl disable --now trashcan-dash trashcan-sensord
sudo rm -f /etc/systemd/system/trashcan-{dash,sensord}.service /usr/local/bin/trashcan-top
sudo rm -rf /opt/trashcan
sudo systemctl daemon-reload
sudo ufw status numbered      # then: sudo ufw delete <number of the 8090 rule>
```

### Test the page without the Mac Pro

`python3 dashboard/dash.py --demo --port 8099` serves made-up data at http://127.0.0.1:8099 (used to check the layout).
