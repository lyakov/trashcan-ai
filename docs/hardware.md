# Hardware record

Source: macOS System Information reports, 2026-12-08 (before and after the firmware update). Serial numbers, UUIDs, usernames and network names are left out on purpose.

## Machine

| Item | Value | Notes |
|---|---|---|
| Model | Mac Pro (Late 2013), MacPro6,1 | |
| CPU | 12-Core Intel Xeon E5 (E5-2697 v2), 2.7 GHz, 1 package, Hyper-Threading on | Ivy Bridge-EP: AVX, F16C; no AVX2/FMA. 30 MB L3 |
| RAM | 64 GB: 4 x 16 GB DDR3-1866 ECC (Samsung M393B2G70DB0-CMA), all status ok, ECC enabled | Four modules = quad-channel memory. **Do not upgrade to 128 GB:** on the 12-core, 32 GB modules run at 800 MHz and would cut writing speed on `quality` tiers by about half (decision D17) |
| GPU, Slot-1 | AMD FirePro D700, 6 GB, PCI ID 1002:6798, PCIe 3.0 x16, VBIOS 113-C3861XA-028 | No display attached |
| GPU, Slot-2 | AMD FirePro D700, 6 GB, PCI ID 1002:6798, PCIe 3.0 x16, VBIOS 113-C3861XB-028 | Drives the monitor (Dell P2217H, 1920 x 1080) |
| Storage | APPLE SSD SM1024G, 1 TB, firmware BXZ83A0Q, SMART Verified, TRIM supported | Apple SSD controller, AHCI 1.30, PCIe x4. Not NVMe |
| Ethernet | 2 x Broadcom 57762 (firmware 57762-a1.15) | Linux driver: `tg3` |
| Wi-Fi | Broadcom 802.11a/b/g/n/ac (BCM43xx family, PCI ID 14e4:0135 as reported) | Not used; Ethernet only |
| Bluetooth | Broadcom 20702 over USB | Not needed |
| Thunderbolt | 3 buses, 6 ports, Thunderbolt 2 (20 Gb/s) | Nothing attached |
| SMC | 2.20f18 | |
| Apple power-on self test | Passed (2026-12-08, before and after the firmware update) | |
| Keyboard / mouse | Lenovo USB keyboard, Logitech USB mouse (wired) | Fine for the boot picker and installer |

## Firmware

| Date | macOS | System Firmware (Boot ROM) |
|---|---|---|
| 2026-12-08 | Mojave 10.14.6 (18G103) | 132.0.0.0.0 |
| 2026-12-08 (after Phase 0.0) | Monterey 12.7.6 (21H1320) | **481.0.0.0.0** (final release for MacPro6,1). OS loader 540.120.3 |

## Linux install (Phase 1)

| Date | Item | Value |
|---|---|---|
| 2026-12-08 | OS | Omarchy, installed with LUKS disk encryption. Hostname is `alex-apple-macpro61`; `trashcan` is only the SSH shortcut and Windows hosts entry |
| 2026-12-08 | Kernel after first update | 7.3.6-11-omarchy (Omarchy's own kernel build) |
| 2026-12-08 | Network | Ethernet up, internet working |

## Known-good Linux state (Phase 2)

2026-12-09, `./scripts/verify-gpu.sh`: **PASS** (GPU gate).

| Check | Result |
|---|---|
| Kernel / Mesa / RADV | 7.3.6-15-omarchy / mesa 26.3.1-3 / vulkan-radeon 26.3.1-3 |
| Kernel driver | Both GPUs on `amdgpu` |
| Vulkan | 2 x "AMD Radeon R9 200 / HD 7900 Series (RADV TAHITI)" (D700 reports as Tahiti) |
| VRAM | card1: 7 / 6144 MiB used; card2: 273 / 6144 MiB used (card2 drives the monitor) |
| GPU power level | auto (set to high in Phase 3) |
| Temperatures at idle | CPU package 46 C, GPUs 45 C and 48 C, TC0P 39 C |
| THP / governor | madvise / schedutil (changed in Phase 3) |
| Fan | Resolved: files are in `applesmc.768/hwmon/hwmonN/` (N can change). "Main" fan 789 RPM at idle, range 790 to 1900 RPM. Scripts updated to search for the path |

## System tuning and remote access (Phase 3)

Completed 2026-12-09. Reported done by the user; command outputs not captured.

| Item | State |
|---|---|
| Remote access | SSH from the Windows PC (PowerShell) using a dedicated key (`id_ed25519_trashcan`, `IdentitiesOnly yes`), Windows ssh-agent; IP reserved on the router; `trashcan` in the Windows hosts file |
| SSH server | Password and root login off (`config/ssh/10-trashcan.conf`) |
| Firewall | `ufw` active; SSH 22, 8080, 8081, 3000 allowed from the home network only |
| Sleep | sleep, suspend, hibernate and hybrid-sleep targets masked |
| Tuning service | `trashcan-tune.service` enabled: performance governor, THP always, GPU power level high, fan floor 1300 RPM |
| Stress test | 10-minute 24-thread CPU stress test (`stress-ng --cpu 24`), 2026-12-09. First run: hottest core 83.0 C, fan stuck at 1301 RPM. Retest with fan service: package 77.0 C, core 76.0 C, GPU 70.0 C, fan 1684 RPM. See below |
| Tools | `tmux` installed; Claude Code available for Phase 4 onward |

### Tuned baseline (2026-12-09, `./scripts/verify-gpu.sh`: PASS)

| Check | Before tuning (Phase 2) | After tuning (Phase 3) |
|---|---|---|
| GPU power level | auto / auto | high / high |
| THP | madvise | always |
| CPU governor | schedutil | performance |
| Fan | 789 RPM (min 790) | 1300 RPM (min 1300, max 1900) |
| VRAM used, card1 / card2 (display) | 7 / 273 MiB | 7 / 357 MiB |
| Idle temps: CPU package, Core 0, GPUs, TC0P | 46, 40, 45 / 48, 39 C | 51, 46, 53 / 57, 38 C |
| `trashcan-tune` service | not installed | active |

Idle GPU temperatures are about 8 to 9 C higher with the power level forced to high. This is the expected trade-off, well below the 120 C limit. Kernel, Mesa and RADV unchanged (7.3.6-15-omarchy, 26.3.1-3).

### Stress test finding: fan did not ramp (2026-12-09)

During the 10-minute CPU stress test the fan stayed at the 1300 RPM floor (peak 1301) while the hottest core reached 83 C (Intel "high" mark 79 C, critical 99 C) and the GPUs reached 77 C with no GPU load. The SMC on this machine does not appear to raise the fan at these temperatures. CPU-only load passed with margin, but the quality tier loads CPU and GPUs together on one shared heatsink, so temperatures will be higher. Fix: `trashcan-fan.service` (decision D9, Phase 3 section 3.4.1).

**Retest with the fan service, 2026-12-09 (same 10-minute `stress-ng --cpu 24`): PASS**

| Peak | Without fan service | With fan service | Change |
|---|---|---|---|
| CPU package | not recorded | 77.0 C | |
| Hottest core | 83.0 C | 76.0 C | -7 C |
| GPU edge | 77.0 C | 70.0 C | -7 C |
| Fan | 1301 RPM | 1684 RPM | +383 RPM |

The fan now responds to load. CPU stays under Intel's 79 C "high" mark. The service settled at about 1700 RPM, leaving about 200 RPM of headroom for combined CPU and GPU load in later phases.

## llama.cpp build (Phase 4)

| Date | Item | Value |
|---|---|---|
| 2026-12-09 | Version | b13120 (commit 1352b6e50), built on the Mac Pro with Vulkan, `GGML_NATIVE=ON`, static |
| 2026-12-09 | Devices | Vulkan0: 6144 MiB, 5658 free (drives the monitor). Vulkan1: 6144 MiB, 6131 free |

| 2026-12-09 | Install | `/opt/llama.cpp/bin` (llama-server, llama-bench, llama-cli); `llama` service user (groups video, render); `/srv/llm/models` (llama group, setgid); `/etc/trashcan` |
| 2026-12-09 | Check | `verify-gpu.sh` PASS: llama.cpp sees 2 Vulkan devices; fan and tune services active |

Vulkan0 has about 470 MiB less free memory because of the desktop. When a model splits across both GPUs, give Vulkan0 the smaller share if it runs short (for example `--tensor-split 45,55`).

## First model tests (Phase 5, 2026-12-09)

| Tier | Model | Thinking | Generation | Note |
|---|---|---|---|---|
| fast | Qwen3.5-4B Q4_K_M | off | 25.7 tok/s | Fully on both GPUs |
| code | Qwen3.5-9B Q4_K_M | off / on | 18.6 / 17.5 tok/s | Fully on both GPUs. Gribben: 19.0 |
| quality | Qwen3.6-35B-A3B UD-Q4_K_M | on | 14.4 tok/s | Experts in RAM, 12 threads. Gribben: 7.04 |

Build check: `objdump` finds 0 AVX2/FMA instructions and 3141 AVX instructions in `llama-server` (b13120).

## Update log

| Date | Change | `verify-gpu.sh` |
|---|---|---|
| 2026-12-18 | Omarchy update: kernel 7.3.6-15 to 7.3.8-4-omarchy. Mesa and vulkan-radeon unchanged (26.3.1-3) | PASS (2 x amdgpu, 2 x RADV, llama.cpp sees both, tune and fan services active) |

## Serving (Phase 6)

| Date | Step | Result |
|---|---|---|
| 2026-12-18 | 6.1 API key, 6.2 `llama-server` (:8080) and `llama-embed` (:8081) services | Both active. `/v1/models` lists fast, code, code-think, quality; request without key refused (401); `ask` answered with `code` (32k context loaded without memory errors); embeddings return 768 dimensions |
| 2026-12-18 | 6.3 Open WebUI (Podman quadlet, port 3000) | Active; API key filled in; admin account created; chat with `code` answered from the Windows browser. Container uses about 5 GB RAM (peak 6 GB) |
| 2026-12-18 | 6.3 RAG test (small text file with made-up facts, attached in chat) | Settings matched the doc. Both `code` and `quality` answered all three facts correctly with a source link to the file. Time to answer: `code` 44 s, `quality` 170 s (includes loading the 21 GB model when switching from `code`). Second `quality` question in the same chat, model already loaded: **4 s total** (2 s thinking), correct with citation |
| 2026-12-18 | 6.6 Windows access | `TRASHCAN_API_KEY` saved as a Windows user variable; `curl.exe` lists all four presets from Windows (each model process listens only on 127.0.0.1; only the router on :8080 is reachable); `ask.ps1` answered from PowerShell |
| 2026-12-18 | Per-request thinking switch | `chat_template_kwargs.enable_thinking=true` on `code` is ignored; `code-think` preset kept (D10) |
| 2026-12-18 | 6.5 Agent tool: OpenCode on the Mac Pro (`~/.config/opencode/opencode.jsonc`, provider `trashcan`, default `code`) | Test task "create primes.py and run it" in `~/scratch`: file written, command run, correct output (15 primes). 1 min 18 s for the whole task, 19.0 tok/s |

## Benchmarks (Phase 7, 2026-12-19, llama.cpp b13120, kernel 7.3.8-4)

`llama-bench` (model alone, 3 runs each; full tables in `docs/benchmarks.md`):

| Tier | Reading input, pp512 | Generating, tg128 |
|---|---|---|
| fast (Qwen3.5-4B) | 273 tok/s | 27.6 tok/s |
| code (Qwen3.5-9B) | 147 tok/s | 19.7 tok/s |
| quality (Qwen3.6-35B-A3B, experts in RAM) | 86 tok/s | 16.0 tok/s |

Time to first token through the server, 5,360-token prompt (prompt cache off), two runs, identical within 1 s:

| Tier | Reading the prompt | Reading speed | Wall time incl. model switch |
|---|---|---|---|
| code | 28.1 s | 190 tok/s | 32 s |
| quality | 62.2 to 62.6 s | 85 to 86 tok/s | 70 s |

Switching to `quality` added only about 8 s, because the model file was already in memory (Linux keeps recently read files in RAM). The 170 s seen in Phase 6 was the first load after boot, read from the SSD.

Temperatures during `llama-bench` (CPU and both GPUs): CPU package 66 C, GPU edge 66 C, fan 1456 RPM. Fan service working, about 450 RPM of headroom left.

Tuning experiment (7.3), 2026-12-19: moving `quality` experts from RAM to the GPUs (`n-cpu-moe` 30, 24, 18) was slower in every case for reading input (67, 58, 55 vs 86 tok/s). No out-of-memory errors. Kept at 99 (decision D11).

## Disk layout and snapshots (checked 2026-12-19)

btrfs on LUKS. Subvolumes: `@` mounted at `/`, `@home` at `/home`, `@log` at `/var/log`, `@pkg` at `/var/cache/pacman/pkg`, plus `@factory`. Snapper config `root` covers `/` only; `NUMBER_LIMIT 5`, `TIMELINE_CREATE no`. `/srv/llm/models`, `/opt/llama.cpp` and `/etc/trashcan` are inside `@`, so they are part of every snapshot and are rolled back with it. Boot menu (systemd-boot) lists one entry per snapshot. `omarchy snapshot` supports `create`, `list`, `boot N`, `restore N`, `restore --cancel`.

## Backups

| Date | What | Size | Copies |
|---|---|---|---|
| 2026-12-19 | Open WebUI volume export (`openwebui-2026-12-19.tar`) | 279 MB | Mac Pro `~/backups/`, Windows `Documents\trashcan-backups\` (copied at 110 MB/s) |

## Telemetry dashboard (D12), first readings 2026-12-19

`quality` writing an answer: system 268 W (SMC), GPUs 140 W, CPU package 89 W (RAPL 88 W), memory 14 W; CPU 73 C, GPUs 68 / 73 C; fan 1633 RPM (floor 1636); GPU busy 28 to 29%; writing 13.9 tok/s live, last request 13.4 tok/s writing and 61 tok/s reading (633-token prompt). Efficiency: **0.052 tok/s per W, 19.3 J per token**. Idle: about 150 to 170 W, GPUs about 107 W.

## GPU power level auto (D13), 2026-12-19

Idle baseline with `auto`: **system 70 W, GPUs 24 W, hottest GPU 53 C** (was 152 W / 106 W / 59 C with `high`). Speed: `code` 147.5 / 19.7 tok/s unchanged; `quality` 84.8 / 15.1 tok/s (was 86.3 / 16.0). Earlier entries in this file that show "power level: high" are from before this change.
