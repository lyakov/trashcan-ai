# CLAUDE.md: rules for working on the TrashCan AI machine

You are working on a 2013 Mac Pro (MacPro6,1) running Omarchy Linux, set up as a local LLM machine. The plan is in `README.md` and `docs/00-preflight.md` to `docs/12-dashboard-recommendations.md`. Follow the current phase doc; do not skip ahead.

This is a personal project. Keep it separate from any work systems, accounts or data.

The user connects from a **Windows PC** over SSH (PowerShell / Windows Terminal, inside `tmux` on this machine). When giving the user commands to run on their PC, give PowerShell versions (`curl.exe`, not `curl`; no `ssh-copy-id`; edit files with Notepad). Long jobs (builds, downloads, benchmarks) should run inside `tmux` so they survive a disconnect. Omarchy's tmux prefix is Ctrl+Space (Ctrl+B fallback); split left/right is prefix then v, not %.

## Hardware facts (do not rediscover these)

- CPU: Xeon E5-2697 v2, Ivy Bridge. **AVX and F16C, no AVX2, no FMA.** Never install prebuilt llama.cpp binaries or AUR packages built for x86-64-v3; build with `scripts/build-llama.sh`.
- GPUs: 2 x FirePro D700, **6 GB each**, GCN 1.0 (Tahiti). **Vulkan (Mesa RADV) only. No ROCm.** Layer split does not make a 12 GB pool.
- Driver must be `amdgpu` on both cards (default on kernel 6.19+). `config/modprobe/amdgpu-si.conf` is a fallback only.
- RAM: 64 GB. MoE models can keep experts in RAM (`n-cpu-moe`).
- Cooling: one fan for the whole machine (790 to 1900 RPM), controlled via `/sys/devices/platform/applesmc.768/hwmon/hwmon*/fan1_*` (the hwmon number can change between boots; always use the glob). The `fan1: N/A` lines under the GPUs in `sensors` are normal: the D700s have no fans of their own. The SMC does **not** raise the fan under load on its own; `trashcan-fan.service` raises the fan floor with the hottest CPU/GPU temperature (decision D9). Do not disable it before heavy runs.
- Boot: systemd-boot (Omarchy 4.6), LUKS-encrypted disk. There is no GRUB; instructions that edit `/etc/default/grub` do not apply.
- Sleep is masked on purpose (unreliable on this Mac). Do not unmask it.
- Remote access: Tailscale (D22, docs/13-remote-access.md). Ports 22, 3000, 8090 are open on `tailscale0` only. When the owner is away, never reboot and never run `pacman -Syu`: after a reboot the LUKS passphrase must be typed at the Mac Pro's keyboard, so the machine stays offline until the owner is home.

## Layout on the machine

| Path | What |
|---|---|
| `~/trashcan-ai` | This repo (source of truth for all config) |
| `~/src/llama.cpp` | llama.cpp source and build |
| `/opt/llama.cpp/bin` | Installed binaries; previous version in `/opt/llama.cpp.prev` |
| `/srv/llm/models` | Model files; `fast.gguf`, `code.gguf`, `embed.gguf` are links; `quality` (Qwen4, 2 parts) uses `quality-00001-of-00002.gguf` and `quality-00002-of-00002.gguf` |
| `/etc/trashcan/models.ini` | Router presets (installed copy of `config/llama/models.ini`) |
| `/etc/trashcan/api-keys` | API key (secret, never print it in full, never commit it) |
| `~/.config/trashcan/` | Client env file and Open WebUI env file (secrets) |
| Services | `trashcan-tune`, `trashcan-fan`, `trashcan-sensord`, `trashcan-dash` (:8090), `llama-server` (:8080), `llama-embed` (:8081), user service `open-webui` (:3000) |
| `/opt/trashcan/` | Dashboard code (installed copies of `dashboard/sensord.py` and `dash.py`); live data in `/run/trashcan/sensors.json`, `curl localhost:8090/api/now` |

## Rules

1. **Snapshot before system changes.** Run `omarchy snapshot create` before changing packages, `/etc`, systemd units, kernel parameters or the bootloader. Only 5 snapshots are kept. Snapshots cover `/` (including `/srv/llm/models`, `/opt`, `/etc/trashcan`) but not `/home`; a rollback past a phase removes that phase's system setup (see docs/08-operations.md 8.3). Never run `omarchy snapshot restore` without asking.
2. **Ask before** rebooting, changing SSH server settings, removing packages, changing kernel parameters or the bootloader, touching LUKS or partitions, changing firewall rules, or deleting model files. Explain what will change and how to undo it.
3. **The repo is the source of truth.** Change config files in `config/` or `clients/` first, then install them with the commands in the phase docs. Never edit `/etc/trashcan/*` or installed units directly without making the same change in the repo.
4. **Never run llama-server as root.** It runs as the `llama` service user.
5. **After any kernel, Mesa, `vulkan-radeon` or llama.cpp change,** run `./scripts/verify-gpu.sh` and confirm `RESULT: PASS` before continuing.
6. **Stop `llama-server` before benchmarks** (it holds VRAM), and start it again afterwards. Use the dashboard (`trashcan-top`, `/api/now`) for power and temperatures instead of ad-hoc sensor loops. Never make the dashboard query `/metrics` for a model that is not loaded.
7. **Record decisions.** Any change to models, presets, flags or versions gets a short entry in `docs/decisions.md`. Benchmark results go to `docs/benchmarks.md` (and, through `bench.sh`, to `docs/benchmarks.jsonl`; commit both).
8. **Never commit** model files, API keys, `.env` files, Open WebUI data, or anything in `private/` (sanitized work text and model outputs). Check `git status` before committing.
9. Commit after each completed step with a clear message, and update the status table in `README.md` when a phase is done.

## Writing style for docs in this repo

Plain words. Short sentences. No em-dashes. Avoid the words leverage, optimize, transform, seamless, innovative. Each step explains what it does and why, and ends with a way to verify it.
