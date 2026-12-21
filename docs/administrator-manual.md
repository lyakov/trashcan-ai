# TrashCan AI | Administrator manual

**Version 1.1 · December 21, 2026**  
For the operator of the MacPro6,1 running Omarchy Linux. Commands target the documented installation. Confirm the live state before changing it. The procedures below combine repository instructions with recommended recovery and verification steps. They have not been executed against the live Mac Pro during this review.

[Health check](#1-first-five-minutes) · [Architecture](#2-service-map) · [Build](#3-install-or-rebuild) · [Access](#4-manage-access) · [Models](#5-manage-models-and-document-retrieval) · [Monitoring](#6-operate-the-dashboard) · [Benchmarks](#7-measure-performance) · [Maintenance](#8-change-and-rollback) · [Backups](#9-backup-and-recovery) · [Incidents](#10-incident-playbook) · [tmux reference](#appendix-a-tmux-command-reference-for-omarchy-linux)

## 1. First five minutes

Use this sequence after startup, maintenance or a failure report. Assume an existing install under `~/trashcan-ai`. Run Bash blocks as that user. Use elevated privileges only where explicitly shown. Run user-level Podman and systemd commands as the account that owns Open WebUI.

1. Unlock the encrypted disk at the Mac Pro keyboard. Services should start before desktop login. No remote SSH session is possible until the system boots.
2. From Windows PowerShell, check name resolution and connect.

```powershell
Test-NetConnection trashcan -Port 22
ssh trashcan
```

3. On Linux, inspect state before restarting anything.

```bash
cd "$HOME/trashcan-ai"
git status --short
git rev-parse --short HEAD
cat /opt/llama.cpp/VERSION
systemctl --failed --no-pager
systemctl is-active trashcan-tune trashcan-fan llama-server llama-embed
systemctl is-active trashcan-sensord trashcan-dash
systemctl --user is-active open-webui
df -h / /home /srv
free -h
```

Expect active units, sufficient disk space and no unexplained failures. The tune unit can be active after its startup task exits. Check the individual unit if a line reads inactive or failed. A missing user service may mean you signed in under the wrong account.

4. Confirm the dashboard and routing. The test prompt may evict the active chat model. Wait for any ongoing work to finish.

```bash
curl -fsS http://127.0.0.1:8090/api/now | jq '.power, .models.loaded'
./scripts/ask -m fast "Reply with the word ready."
```

5. Check Open WebUI at [port 3000](http://trashcan:3000). Test a short chat followed by a small document containing a unique test fact. A working chat alone leaves the embedding path untested. After driver or kernel changes run `./scripts/verify-gpu.sh` and require `RESULT: PASS` before heavy work.

**Shutdown.** Confirm there are no active generations, benchmark writes, transfers or builds. From Windows use `ssh -t trashcan sudo systemctl poweroff`. A new boot needs a person at the keyboard. Sleep is disabled in this installation.

## 2. Service map

| Component | Owner or scope | Network and purpose |
|---|---|---|
| SSH | System | TCP 22, Windows administration |
| Open WebUI | Operator's rootless Podman user service | TCP 3000, chats, uploads and document retrieval |
| `llama-server` | System account `llama` | TCP 8080, chat router and metrics, one loaded chat model |
| `llama-embed` | System account `llama` | TCP 8081, CPU-only document embeddings |
| `trashcan-tune` and `trashcan-fan` | System | Startup tuning and dynamic fan floor |
| `trashcan-sensord` | Privileged helper | No network, writes `/run/trashcan/sensors.json` |
| `trashcan-dash` | Dynamic unprivileged user | TCP 8090, web dashboard and telemetry API |

**Port 8081 is occupied.** Before adding an experimental engine, inspect `ss -ltn` and reserve a separate unused loopback port. Keep the production router and experimental GPU benchmarks separate. Strata and the proposed multi-agent environment are outside the installed baseline.

### Hardware and storage

The recorded CPU is an E5-2697 v2 with 12 cores and 24 threads, AVX and F16C, without AVX2 or FMA. The two D700 cards report RADV TAHITI. Each has 6 GB VRAM. A single allocation cannot assume a pooled 12 GB. The second card drives the monitor. The machine has 64 GB DDR3-1866.

| Location | Contents and recovery implications |
|---|---|
| `~/trashcan-ai` | Git checkout. Pulling changes alone does not update installed files. |
| `~/src/llama.cpp` | Local build source and build artifacts |
| `/opt/llama.cpp` and `/opt/llama.cpp.prev` | Installed binaries and one previous install |
| `/etc/trashcan/` | Live presets and shared API key file |
| `/srv/llm/models/` | Downloaded weights and stable model links |
| `~/.config/trashcan/` | Local client and WebUI environment files, sensitive |
| `~/.config/containers/systemd/` | Open WebUI Quadlet definition |
| `open-webui` Podman volume | Chats, accounts, uploads and stored settings |
| `/opt/trashcan/` | Installed dashboard Python files |
| `/var/lib/trashcan-dash/` | Telemetry history and request database |
| `/srv/trashcan-bench/` | Dashboard-readable copy of benchmark JSONL |
| `~/trashcan-ai/private/` | Ignored source material and generated reports. Never publish. |

## 3. Install or rebuild

For an existing system, begin at section 1. The following sequence is for provisioning or disaster recovery. Use the linked phase instructions for the exact firmware, disk, driver and package steps. Installation can erase the target disk. Confirm the machine, backup and recovery method before starting.

| Step | Procedure | Evidence before continuing |
|---|---|---|
| 1 | [Preflight](https://github.com/lyakov/trashcan-ai/blob/main/docs/00-preflight.md) and [Omarchy installation](https://github.com/lyakov/trashcan-ai/blob/main/docs/01-install-omarchy.md) | Backups verified, local boot and disk unlock work |
| 2 | [Hardware validation](https://github.com/lyakov/trashcan-ai/blob/main/docs/02-hardware-validation.md) | Both D700s visible under Vulkan, hardware check passes |
| 3 | [SSH, firewall and tuning](https://github.com/lyakov/trashcan-ai/blob/main/docs/03-system-tuning.md) | Second SSH connection succeeds, fan responds under load, LAN rules reviewed |
| 4 | [Build llama.cpp](https://github.com/lyakov/trashcan-ai/blob/main/docs/04-build-llama-cpp.md) | Service user and groups exist, installed version matches approved build |
| 5 | [Model installation](https://github.com/lyakov/trashcan-ai/blob/main/docs/05-models.md) | Each required link resolves and the service account can read it |
| 6 | [Serving and clients](https://github.com/lyakov/trashcan-ai/blob/main/docs/06-serving-and-clients.md) | Authentication, chat, embeddings and browser retrieval pass |
| 7 | [Dashboard installation, section 8.8](https://github.com/lyakov/trashcan-ai/blob/main/docs/08-operations.md) | Sensors, services and a completed request appear |
| 8 | [Benchmarking](https://github.com/lyakov/trashcan-ai/blob/main/docs/07-benchmarks.md) and [notes](https://github.com/lyakov/trashcan-ai/blob/main/docs/10-notes-pipeline.md) | Baseline and synthetic evidence checks recorded |

### Build and populate the model store

After completing the phase 4 prerequisites and refreshing group membership, start `tmux new-session -A -s maintenance`. Confirm free space for weights, builds and snapshots. Run one step at a time. Stop on a nonzero exit. The install script replaces the existing previous-build directory, so preserve a needed rollback copy first.

```bash
cd "$HOME/trashcan-ai"
head -n 1 config/llama/PINNED
./scripts/build-llama.sh
./scripts/install-llama.sh
cat /opt/llama.cpp/VERSION
```

The reviewed pin is `b13120`. Compile on this Mac Pro to avoid unsupported instructions. For a complete installation including the Qwen4 trial, run the following downloads in sequence. The code and code-think presets share weights.

```bash
./scripts/download-models.sh embed
./scripts/download-models.sh fast
./scripts/download-models.sh code
./scripts/download-models.sh quality
./scripts/download-models.sh quality-next
ls -lh /srv/llm/models/*.gguf
sudo install -m 0640 -o root -g llama config/llama/models.ini /etc/trashcan/models.ini
```

Confirm both Qwen4 shards exist. The router points at the first shard. If the trial is intentionally excluded, reconcile the installed preset list with available files before allowing users to select it.

### Bring up services

Provision the key and client files using [section 6.1](https://github.com/lyakov/trashcan-ai/blob/main/docs/06-serving-and-clients.md) only on a new installation. Running key generation again changes the shared credential. Confirm service account access without printing it.

```bash
sudo -u llama test -r /etc/trashcan/api-keys && echo "Key readable"
sudo -u llama test -r /etc/trashcan/models.ini && echo "Presets readable"
sudo install -m 0644 config/systemd/llama-server.service config/systemd/llama-embed.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now llama-server llama-embed
```

Follow section 6.3 to install Podman, enable user lingering, provision the private environment file and install the Quadlet. First registration grants administrator rights. Complete registration on the trusted machine before allowing others to connect. Check `loginctl show-user "$USER" -p Linger` and `systemctl --user status open-webui --no-pager`. Review only sanitized output when sharing diagnostics.

## 4. Manage access

**Network boundary.** The supplied model services listen on all IPv4 interfaces. The shared API key authenticates requests but HTTP does not encrypt them. Treat the dashboard as LAN-visible operational data. Do not forward these ports through the router. Keep untrusted clients off this network. If only one workstation needs access, consider narrowing firewall rules after testing container connectivity.

```bash
ip -brief address
ss -ltn
sudo ufw status numbered
```

Match rules to the actual trusted subnet. Keep the current SSH session open and test a second Windows connection before closing it after any SSH or firewall change. Retain local console access. Do not copy another network's example subnet.

**Client onboarding.** Configure the Windows SSH alias and hostname using phase 3.1. A browser account and a model API key serve different purposes. Give browser users only the access they need. For an authorized command-line client, provision the key by the approved private method in phase 6.6, then open a new PowerShell session. Never include the key in a ticket or repository.

```powershell
New-Item -ItemType Directory -Force "$env:USERPROFILE\bin"
scp trashcan:trashcan-ai/clients/windows/ask.ps1 "$env:USERPROFILE\bin\ask.ps1"
Test-Path Env:TRASHCAN_API_KEY
& "$env:USERPROFILE\bin\ask.ps1" -m code "Reply with ready."
```

Review the downloaded script before running it. Follow the workstation's script policy. The helper accepts only four models. For `quality-next`, use browser chat or Linux `scripts/ask`.

**Rotate the shared key during a maintenance window.**

1. Inventory local shell clients, Windows clients, both model services, WebUI chat and embedding settings, and any agent tools. Stop new work.
2. Generate a fresh key using the phase 6.1 server procedure. Verify owner `root:llama`, mode `0640`. Update the operator's client environment and WebUI environment privately, mode `0600`. The operator configuration directory should be `0700`.
3. Restart both model services. Update both saved connections in the WebUI Admin Panel, then update each authorized client. Changing the initial environment file alone may leave stored settings unchanged.
4. Test a new chat, a fresh document upload and a direct client request. Verify that unauthenticated requests to the protected chat endpoint fail. If exposure prompted rotation, do not reinstate the compromised key.
5. Record the time and clients updated without recording credential values. Recheck after any root snapshot restore.

## 5. Manage models and document retrieval

| Preset | Context | Operational settings |
|---|---:|---|
| `fast` | 16K | Qwen3.5-4B, tensor split, thinking off |
| `code` | 32K | Qwen3.5-9B, tensor split, thinking off |
| `code-think` | 32K | Same 9B model with thinking enabled |
| `quality` | 16K | Qwen3.6-35B-A3B, 12 threads, experts in RAM, 2,048 microbatch |
| `quality-next` | 32K | Qwen4-35B-A3B trial, 12 threads, experts in RAM, 4,096 microbatch, two-token MTP |
| `embed` | 2,048 | Separate CPU-only nomic embedding server, four threads |

The [router unit](https://github.com/lyakov/trashcan-ai/blob/main/config/systemd/llama-server.service) loads one model. The [embedding unit](https://github.com/lyakov/trashcan-ai/blob/main/config/systemd/llama-embed.service) runs independently. Preserve the [D19 settings](https://github.com/lyakov/trashcan-ai/blob/main/docs/decisions.md) unless matched tests support a change.

### Change a preset or model

1. Record the current Git commit, model link targets and installed settings. Check for local edits. Save a protected copy of the working preset outside Git. For multipart weights, record every shard.
2. Check free space and the intended files before running the downloader. It can repoint tier links. Retain the old targets. Change one variable per trial.
3. Compare the repository and installed files. A difference is expected for a proposed change. Review it before installing.

```bash
cd "$HOME/trashcan-ai"
sudo diff -u /etc/trashcan/models.ini config/llama/models.ini
```

4. Install the reviewed preset using the section 3 install command. Restart `llama-server` for chat changes or `llama-embed` for embedding changes. Verify the affected tier and run a matched test. If replacing the embedding model, check existing and newly indexed documents separately.
5. If the test fails, restore the original links and saved configuration, restart the affected service and repeat the smoke test. Record settings, measurements and outcome in the decision log.

### Open WebUI settings

Under Admin Panel → Settings, verify the stored values. The host addresses below apply inside the container.

| Setting | Project value |
|---|---|
| Chat connection | `http://host.containers.internal:8080/v1` with shared key |
| Document embeddings | OpenAI-compatible engine at `http://host.containers.internal:8081/v1` with shared key |
| Chunk size / overlap / top K | 1,000 / 100 / 4 |
| Default chat | `code` |
| Ollama connection | Off |
| Automatic titles, tags and follow-ups | Off to avoid extra queued requests and model swaps |

If chat fails only in the browser, check host reachability from the container.

```bash
podman exec open-webui python3 -c "import urllib.request; print(urllib.request.urlopen('http://host.containers.internal:8080/health').status)"
```

A successful health response confirms network reachability only. Check the saved key and model list separately. If the container hostname fails, investigate resolution and the permitted LAN address before changing firewall scope.

## 6. Operate the dashboard

The [operations runbook](https://github.com/lyakov/trashcan-ai/blob/main/docs/08-operations.md) covers first installation. For updates to an existing installation, review the changes and retain the prior installed versions before copying files.

```bash
cd "$HOME/trashcan-ai"
sudo install -m 0755 dashboard/sensord.py dashboard/dash.py dashboard/storage.py /opt/trashcan/
sudo install -m 0755 dashboard/trashcan-top /usr/local/bin/trashcan-top
sudo systemctl restart trashcan-sensord trashcan-dash
systemctl is-active trashcan-sensord trashcan-dash
```

If unit files also changed, reinstall the reviewed units and run `sudo systemctl daemon-reload` before restarting. Keep the root sensor helper isolated from the network. Preserve the dashboard's unprivileged account.

### Verify the data path

```bash
curl -fsS http://127.0.0.1:8090/api/now | jq '.power, .models.loaded'
curl -fsS 'http://127.0.0.1:8090/api/summary?days=7' | jq '.models'
curl -fsS 'http://127.0.0.1:8090/api/requests?days=7&model=quality-next' | jq 'keys'
curl -fsS http://127.0.0.1:8090/api/bench | jq '.results | length'
```

Use `trashcan-top` over SSH for a terminal view. Live sensors normally update every two seconds. The log reader can take 20 seconds to report a completed request. Investigate amber freshness indicators above 10 seconds for sensors or model server and 90 seconds for request logs. Check the helper before assuming a missing reading means zero.

The web page keeps a recent request list and about 24 hours of charts. SQLite holds up to 90 days of request records. Energy is estimated from sampled system power and includes prompt processing. Historical rows without power samples may have blank energy. An ordinary shell restart should not erase these records.

```bash
sudo sqlite3 -readonly /var/lib/trashcan-dash/history.sqlite 'SELECT count(*) FROM requests;'
```

### Refresh benchmark comparisons

Create the shared directory once as the operator responsible for publishing benchmark counts. The dashboard cannot read the operator's home folder.

```bash
cd "$HOME/trashcan-ai"
sudo install -d -o "$USER" -m 0755 /srv/trashcan-bench
python3 -I scripts/bench_record.py sync
cmp docs/benchmarks.jsonl /srv/trashcan-bench/benchmarks.jsonl
```

A successful `cmp` is silent. Repeat sync after pulling new benchmark data. Confirm a newly recorded result appears in the UI once. Phase 12.1 has recorded Mac Pro verification. Phase 12.2 has off-machine tests. Verify live comparison before relying on it. Imported rows may have missing settings or fallback kernel details. Use original benchmark headings for provenance.

## 7. Measure performance

Use a quiet machine. Keep prompt length, model, cache state and output limit comparable. Record installed version, preset, kernel, temperatures and background work. Run one warm-up and at least five timed runs for a decision. Report median and range.

```bash
cd "$HOME/trashcan-ai"
./scripts/bench.sh ttft quality-next
./scripts/bench.sh write quality-next
git status --short
git diff --stat
```

These commands use the running server and append benchmark data. The non-streaming `ttft` test reports prompt timing. Do not equate it with instrumented client first-token latency. For standalone llama-bench runs, use the [benchmark procedure](https://github.com/lyakov/trashcan-ai/blob/main/docs/07-benchmarks.md) and release the chat GPU allocation first. Restore service even if a test fails.

Reference points from [Phase 11](https://github.com/lyakov/trashcan-ai/blob/main/docs/11-quality-next-performance-assessment.md) are 37.9 seconds for the matched 5,360-token read and about 13 generated tokens/s on short prompts. Checked meeting runs took 590 and 612 seconds. Their median was 601 seconds, above the strict 588-second goal. Do not promote a change based on speed alone.

**Notes regression.** Use a synthetic fixture in `private/`. Run `./scripts/notes-pipeline.sh meeting private/meeting-demo.txt quality-next`. Check `cleaned.txt`, `items.json`, the report and its attribution check. Defaults are about 1,100 words per part, 800 thinking tokens for extraction and 1,000 for composition. Check truncation, owners, dates, missing items and incorrect speakers. Only counts and settings belong in benchmark files. Inspect both Markdown and JSONL diffs before staging anything.

**Monitoring overhead.** The proposed goal is under 1%. During a controlled window, compare alternating paired runs with dashboard services off and on. Keep fan control running, collect timings independently, restore the initial service state and report inconclusive results if normal variation masks the effect.

## 8. Change and rollback

Before a disruptive change, arrange physical access, save current settings and back up user data. Review `git status` before pulling. Benchmark outputs are tracked and may contain legitimate uncommitted work. Do not discard them or use a broad staging command.

### Omarchy and GPU stack

1. Run `omarchy snapshot create` and `omarchy snapshot list` immediately before the change. Record the snapshot number. The documented system keeps five numbered snapshots. Confirm local retention.
2. Run `omarchy update` in the maintenance window. Reboot when ready for physical unlock.
3. Repeat section 1, verify both GPUs, run a short prompt and check temperatures and fan response. Record `uname -r` and `pacman -Q mesa vulkan-radeon`.
4. If the upgrade breaks the GPU stack, select the known-good number from `omarchy snapshot list`. Replace N in `omarchy snapshot boot N` with that number. Boot it temporarily and verify operation. If normal boot fails, use the systemd-boot snapshot entry from the local console.
5. After confirming the snapshot works, use `omarchy snapshot restore N` to make it permanent. Follow the prompts and recheck the system after restart. If canceling a pending restore before restart, use `omarchy snapshot restore --cancel`.

**Recovery boundary.** On this installation, root snapshots include `/etc`, `/opt`, `/srv` and `/var/lib`. They can revert model weights, API keys, dashboard history and system units. They exclude `/home` and `/var/log`. A newer Git checkout, WebUI volume or client credential can therefore be out of step with restored services. Reconcile them before reopening access.

### llama.cpp

Build only for a specific feature or fix. Record the old pin, source revision and installed version. Set `LLAMA_REF` to the reviewed tag when invoking `./scripts/build-llama.sh`. Verify the build before installation. Keep the prior pin and any needed previous binary copy outside the install path.

During the outage, stop both `llama-server` and `llama-embed`, run `./scripts/install-llama.sh`, then start both. Test chat, embedding and throughput. Confirm the new pin matches the installed version before committing it.

**Binary rollback.** Verify `/opt/llama.cpp.prev/bin/llama-server` exists and is executable. With both services stopped, move the rejected installation to a unique recovery directory. Move the verified previous directory back to `/opt/llama.cpp`. Restore the recorded pin without overwriting unrelated edits. Start both units, confirm the version and repeat section 1. If the previous installation is missing, rebuild the recorded good revision first.

## 9. Backup and recovery

Git stores tracked files only. The Open WebUI volume contains account data, uploads, settings and chats. Protect exported archives as sensitive data. Keep a separate secure recovery record for disk access. Back up authorized private material separately if retention is required.

### Export Open WebUI

Run as the Podman owner while the service is normally active. This Bash subshell uses a restrictive file mask, restarts the service on exit and publishes the archive name only after an archive listing succeeds.

```bash
(
  set -eu
  umask 077
  mkdir -p "$HOME/backups"
  archive="$HOME/backups/openwebui-$(date +%Y%m%d-%H%M%S).tar"
  systemctl --user stop open-webui
  trap 'systemctl --user start open-webui' EXIT
  podman volume export open-webui > "$archive.partial"
  tar -tf "$archive.partial" >/dev/null
  mv "$archive.partial" "$archive"
  sha256sum "$archive"
)
systemctl --user is-active open-webui
```

Record the checksum. Copy the archive to approved protected storage. In Windows PowerShell, replace the filename with the actual export.

```powershell
$file = 'openwebui-REPLACE_WITH_TIMESTAMP.tar'
$dest = Join-Path $env:USERPROFILE 'Documents\trashcan-backups'
New-Item -ItemType Directory -Force $dest
scp "trashcan:backups/$file" "$dest\"
Get-FileHash -Algorithm SHA256 (Join-Path $dest $file)
```

Compare the hashes. A matching hash confirms transfer, not application recovery. Back up before upgrades, after important uploads or settings changes, and at a frequency consistent with the amount of chat history you can afford to lose.

### Restore after data loss

1. Verify the archive hash and list its contents locally. Record the current image version and export the present volume if recoverable. Plan for downtime.
2. Test import into a separate empty volume using `podman volume create open-webui-restore-test` followed by `podman volume import open-webui-restore-test "$archive"`. First set the shell variable `archive` to the actual absolute backup path. Use a fresh volume name for each rehearsal. An import alone does not prove the application can open the database.
3. Prefer validating the restored copy with an isolated compatible instance. Confirm you have a recovery copy and explicit approval before replacing the active volume. The [restore procedure in section 8.6](https://github.com/lyakov/trashcan-ai/blob/main/docs/08-operations.md) removes existing data.
4. Stop the user service. Confirm the correct account and volume. Follow section 8.6 to recreate the active volume and import the selected archive. If removal fails because a container holds the volume, inspect the container before proceeding. Avoid forced removal.
5. Restart the service. Verify login, a known prior chat, a prior document, a new chat and a fresh document search. Reconcile saved connection credentials if the archive predates key rotation. Keep the recovery copy until acceptance.

## 10. Incident playbook

Inspect locally first. Logs and diagnostic output may contain private content. Share only sanitized excerpts.

```bash
systemctl status llama-server llama-embed --no-pager
journalctl -b -u llama-server -u llama-embed -n 60 --no-pager
journalctl --user -b -u open-webui -n 40 --no-pager
journalctl -b -u trashcan-sensord -u trashcan-dash -n 40 --no-pager
journalctl -b -u trashcan-fan -n 30 --no-pager
```

| Symptom | Investigation and recovery |
|---|---|
| SSH and browser both fail | Check power, physical disk unlock, IP, hostname and LAN rules locally. Do not change SSH policy from your only working session. |
| Illegal instruction | Check for a binary built with AVX2. Rebuild locally or restore the known-good binary. |
| Only one GPU or software rendering | Run the GPU verifier. Review the driver and Mesa change history. Return to the working snapshot if the failure followed an upgrade. |
| GPU allocation fails | Stop competing GPU jobs. Revert recent context or microbatch increases. Verify both 6 GB devices before retesting. |
| Desktop freezes under load | Restore the known-good preset. Check that fast and code use two CPU threads and that the display GPU has headroom. |
| Fan stays at its floor as temperature rises | Stop stress work. Check fan service and sensor readings. Let the machine cool and inspect airflow before resuming. |
| Browser receives authorization errors | Check both stored WebUI keys and the live key file permissions, especially after rollback. |
| Notes end early | Review finish reason and part lengths. Retry with smaller parts. Keep incomplete output clearly marked. |
| Energy blank or log delayed | Check source age, helper status and whether the request predates sampling. Avoid interpreting a gap as zero use. |
| Benchmark comparison empty | Verify shared directory access, sync JSONL and check the API count. Keep the dashboard away from private home files. |

**Close the incident** by recording the affected version, symptom, root cause if known, corrective action, validation result and recovery point. Use [the decision log](https://github.com/lyakov/trashcan-ai/blob/main/docs/decisions.md) for configuration decisions and [the benchmark record](https://github.com/lyakov/trashcan-ai/blob/main/docs/benchmarks.md) for measured results. Keep credentials and private data out of both.

## 11. Maintenance rhythm

| When | Action |
|---|---|
| Every startup | Confirm expected services, disk headroom, sensors and one test request when needed. |
| Before changes | Review the diff, capture versions, back up data, identify the recovery point and arrange physical access. |
| After changes | Test both GPUs, chat, retrieval, notes and dashboard data. Compare representative timings. |
| Every few weeks | Review updates, disk use, backups, stale requests and service failures. Schedule disruptive changes. |
| Periodically | Rehearse restore, review authorized clients, verify retention and reassess the trial model against current workloads. |

Primary references: [hardware](https://github.com/lyakov/trashcan-ai/blob/main/docs/hardware.md) · [operations](https://github.com/lyakov/trashcan-ai/blob/main/docs/08-operations.md) · [dashboard status](https://github.com/lyakov/trashcan-ai/blob/main/docs/12-dashboard-recommendations.md) · [project repository](https://github.com/lyakov/trashcan-ai).

## Appendix A. tmux command reference for Omarchy Linux

Use tmux on the Mac Pro to keep a long job running when Windows disconnects. A **session** is a named workspace, a **window** is like a tab and a **pane** is one terminal within a window. Detaching leaves the workspace running. A Mac Pro reboot, shutdown or tmux server exit ends ordinary sessions.

### A.1 Start, detach and reconnect

From **Windows PowerShell**, open a session for meeting notes. The command creates `notes` if missing or attaches to the existing session. The SSH option `-t` requests an interactive terminal.

```powershell
ssh -t trashcan "tmux new-session -A -s notes"
```

1. Look at the pane before typing. If a pipeline is running, leave it alone. If you see an idle Linux prompt, change to the project directory with `cd "$HOME/trashcan-ai"` and start your job.
2. To detach, press **Ctrl+Space**, release both keys, then press lowercase **d**. If Windows intercepts Ctrl+Space, try **Ctrl+B**, release, then **d**. With the direct SSH command above you return to PowerShell.
3. To check an interrupted connection, list sessions first. Attach without creating a replacement using the second command.

```powershell
ssh trashcan "tmux list-sessions"
ssh -t trashcan "tmux attach-session -t notes"
```

If the session is missing, check that you used the same Linux account and host. Inspect the previous job's output and confirm its status before rerunning. A new empty session does not recover a lost process.

### A.2 Keyboard reference

**Prefix** means press Ctrl+Space or Ctrl+B and release. Then type the indicated key. Uppercase letters require Shift. Shortcuts marked **Direct** need no prefix. These bindings follow [Omarchy 4.6.1](https://github.com/omacom/omarchy/blob/v4.6.1/config/tmux/tmux.conf) and [standard tmux commands](https://man.openbsd.org/tmux.1). Local changes and the Windows terminal can affect them.

| Action | Keys |
|---|---|
| Detach safely | Prefix then `d` |
| Show Omarchy shortcuts | Prefix then `?`. Press `q` inside the help viewer to leave. |
| Choose a session | Prefix then `s`, select with arrows, press Enter |
| Browse windows and sessions | Prefix then `w`, select with arrows, press Enter |
| Rename session | Prefix then uppercase `R`, type name, press Enter |
| Previous or next session | Prefix then uppercase `P` or `N` |
| Create a window in the current directory | Prefix then `c` |
| Rename window | Prefix then lowercase `r`, type name, press Enter |
| Next or previous window | Prefix then lowercase `n` or `p` |
| Select window by number | Direct Alt+1 through Alt+9. Windows start at 1. |
| Split left and right | Prefix then `v`. A new pane opens to the right. |
| Split top and bottom | Prefix then `h`. A new pane opens below. |
| Move to another pane | Prefix then an arrow, or direct Ctrl+Alt+arrow |
| Resize a pane | Direct Ctrl+Alt+Shift+arrow in five-cell steps |
| Enlarge the current pane or restore the layout | Prefix then `z` |
| Enter scrollback | Prefix then `[`, then arrows or Page Up and Page Down |
| Copy in vi copy mode | Press `v`, move to select, then `y` to copy into tmux |
| Leave copy mode without copying | Press Escape or `q` while in copy mode |
| Paste the tmux buffer | Prefix then `]`. Check the destination first. |
| Open the tmux command prompt | Prefix then `:`, type a tmux command without the word tmux, press Enter |

**Avoid accidental termination.** Prefix then `x` kills a pane, prefix then `k` kills a window and direct Alt+Escape kills a pane if the terminal passes it through. Omarchy binds these directly. Do not count on a confirmation prompt. Prefix then `q` reloads the configuration. To leave work running, use prefix then `d`.

### A.3 Practical layout for TrashCan AI

In the `notes` session, use prefix then `r` to name the window `pipeline`. Use prefix then `v` and run `trashcan-top` in the new right pane. Return to the left pane with prefix then Left. Start the pipeline there. Toggle prefix then `z` when you need the full screen. Detach and reconnect as shown above.

The tmux copy buffer and Windows clipboard can be separate over SSH. If an Alt shortcut is intercepted, use the prefix alternatives or the window chooser. Avoid copying private output into a shared clipboard.

### A.4 Administrator shell commands

Run these individually at a Linux shell under the session owner's account. Names are examples. A command targeting `maintenance` requires that session to exist. From inside tmux, switch clients instead of nesting another session.

| Purpose | Linux command |
|---|---|
| Check tmux version | `tmux -V` |
| List active sessions | `tmux ls` |
| Create a detached workspace, once | `tmux new-session -d -s maintenance -c "$HOME/trashcan-ai"` |
| Attach from an ordinary SSH shell | `tmux attach-session -t maintenance` |
| Observe without sending input to the running job | `tmux attach-session -r -t maintenance` |
| Switch from inside tmux | `tmux switch-client -t maintenance` |
| List windows | `tmux list-windows -t maintenance` |
| List panes across all sessions | `tmux list-panes -a` |
| Identify the current session and pane | `tmux display-message -p '#S:#I.#P'` |
| Open a separate shell for logs | `tmux new-window -t maintenance -n logs -c "$HOME/trashcan-ai"` |
| Inspect the last 60 lines of the active pane | `tmux capture-pane -p -S -60 -t maintenance` |
| Read effective prefix keys | `tmux show-options -gv prefix` and `tmux show-options -gv prefix2` |
| Inspect live bindings when the help popup fails | `tmux list-keys -T prefix` and `tmux list-keys -T root` |
| Reload a reviewed configuration | `tmux source-file "$HOME/.config/tmux/tmux.conf"` |
| End a named session after checking all jobs | `tmux kill-session -t maintenance` |

**Before ending a session**, inspect every window and pane, verify that builds, backups and benchmark writes have finished, and save needed evidence. Typing `exit` in an idle shell closes that pane. Closing the last pane can remove the window and ultimately the session. Avoid `tmux kill-server` during routine maintenance because it ends every session on that tmux server.

**Troubleshooting.** If `tmux ls` reports no server, verify the host, account and any custom socket. Running tmux under sudo can select a different server. A read-only attachment prevents ordinary typing into panes but does not hide private output. Review captured text locally and keep it out of Git. For a repeatable check, detach from a disposable session, reconnect and verify the same window names before relying on tmux for a long build.
