# TrashCan AI

A 2013 Mac Pro ("trash can", MacPro6,1) repurposed as a local LLM machine running Omarchy Linux, with llama.cpp on both FirePro D700 GPUs through Vulkan.

**Use:** desktop and LAN model server, powered on when needed. Workloads: best-possible answer quality, document Q&A (RAG), coding help.
**Clients:** Open WebUI in the browser, a command-line helper, and agent tools. Day-to-day access is from a Windows PC (PowerShell over SSH, browser).
**Status:** Phases 0 and 1 complete (2026-12-08): firmware 481.0.0.0.0, Omarchy installed with disk encryption, kernel 7.3.6-11-omarchy. Phase 2 passed 2026-12-09 (2 x amdgpu, 2 x RADV, fan readout fixed). Phase 3 complete 2026-12-09 (SSH from Windows with a dedicated key, firewall, sleep off, tuning and fan services, stress test). Phase 4 complete 2026-12-09 (llama.cpp b13120, Vulkan on both D700s, installed in /opt/llama.cpp). Phase 5 complete 2026-12-09 (four models downloaded and hand-tested: fast 25.7, code 18.6, quality 14.4 tok/s; router presets installed). Phase 6 complete 2026-12-18 (router and embedding services with API key, Open WebUI with RAG, Windows access, `ask`/`ask.ps1`, OpenCode agent on the `code` tier). Phase 7 complete 2026-12-19 (pp512 / tg128: fast 273 / 27.6, code 147 / 19.7, quality 86 / 16.0 tok/s; 5,360-token prompt read in 28 s on code, 62 s on quality; peak 66 C). Tuning test 2026-12-19: keeping all quality experts in RAM is fastest (D11). Phase 8 complete 2026-12-19 (rollback checked on this machine, Open WebUI backed up to Windows). **Setup complete; the machine is in normal use.**

---

## Hardware

| Part | Spec | What it means here |
|---|---|---|
| CPU | Xeon E5-2697 v2, 12 cores / 24 threads, Ivy Bridge | AVX but no AVX2: llama.cpp must be built on the machine |
| RAM | 64 GB DDR3 ECC | Room for a 35B mixture-of-experts model in RAM |
| GPUs | 2 x FirePro D700, 6 GB each (GCN 1.0) | Vulkan only (no ROCm); 6 GB per card, not one 12 GB pool |
| SSD | Apple SM1024G, 1 TB, PCIe AHCI | Standard Linux driver |
| Power | Roughly 250 to 300 W under full load | Run on demand |

## Architecture

```
+-------------------------------------------------------------+
|  Clients (LAN): Open WebUI :3000 | CLI `ask` | agent tools  |
+-----------------------------+-------------------------------+
                              | OpenAI / Anthropic-compatible API
+-----------------------------v-------------------------------+
|  llama-server router :8080 (1 model loaded at a time)       |
|    fast (Qwen3.5-4B) | code / code-think (Qwen3.5-9B) |     |
|    quality (Qwen3.6-35B-A3B, experts in RAM)                 |
|  llama-server embed :8081 (nomic-embed, CPU) for RAG        |
+-------------+----------------------------+------------------+
| Vulkan/RADV |                            | CPU path         |
| D700 #0 6GB | <---- layer split ---->    | 12C/24T, THP,    |
| (+ display) |              D700 #1 6GB   | 64 GB DDR3       |
+-------------+----------------------------+------------------+
|  Omarchy (Arch + Hyprland), kernel 6.19+ (amdgpu), Mesa     |
|  systemd: trashcan-tune, llama-server, llama-embed          |
+-------------------------------------------------------------+
|  Mac Pro 6,1, LUKS-encrypted SSD                            |
+-------------------------------------------------------------+
```

## The guide

| Phase | Doc | Done by | Status |
|---|---|---|---|
| 0 | [Pre-flight (on macOS)](docs/00-preflight.md) | You, by hand | [x] 2026-12-08 |
| 1 | [Install Omarchy](docs/01-install-omarchy.md) | You, by hand | [x] 2026-12-08 |
| 2 | [Hardware validation](docs/02-hardware-validation.md) | You, by hand | [x] 2026-12-09 |
| 3 | [System tuning and remote access](docs/03-system-tuning.md) | You + Claude Code over SSH | [x] 2026-12-09 |
| 4 | [Build llama.cpp](docs/04-build-llama-cpp.md) | Claude Code over SSH | [x] 2026-12-09 |
| 5 | [Models](docs/05-models.md) | Claude Code over SSH | [x] 2026-12-09 |
| 6 | [Serving and clients](docs/06-serving-and-clients.md) | Claude Code over SSH | [x] 2026-12-18 |
| 7 | [Benchmarks](docs/07-benchmarks.md) | Claude Code over SSH | [x] 2026-12-19 |
| 8 | [Operations runbook](docs/08-operations.md) | Reference | [x] 2026-12-19 |

Also: [Decisions and deferred items](docs/decisions.md), [Benchmarks](docs/benchmarks.md), [Hardware record](docs/hardware.md).

**Working method:** Phases 0 to 2 are done by hand, because there is no working OS yet or the display may break. From Phase 3 on, run Claude Code on the Mac Pro over SSH inside this repo. `CLAUDE.md` gives it the hardware limits and safety rules. Every config change is committed here, so the repo is the record of how the machine is built.

## Repo layout

```
docs/       The guide (one file per phase), decisions, benchmarks, hardware record
config/     Files installed onto the machine: router presets, systemd units,
            SSH server settings, tuning script, fallback modprobe options, pinned llama.cpp version
scripts/    verify-gpu.sh, build-llama.sh, install-llama.sh,
            download-models.sh, bench.sh, ask
clients/    Open WebUI quadlet and settings, OpenCode example, local Claude Code wrapper,
            Windows files (SSH config template, ask.ps1)
```

Not in git: model files, API keys, Open WebUI data.

## Deferred

Qwen4-35B-A3B, the Mac Pro Omarchy plugin, a YouTube source still to review, remote access from outside the home. Details in [docs/decisions.md](docs/decisions.md).

## Sources and credits

- [devwithzachary/TrashCanAI](https://github.com/devwithzachary/TrashCanAI): router presets, tuning (THP, governor, GPU power level, fan floor), tiered model strategy. Referenced only; no code copied (no license shown on the repo page).
- [Matthew Gribben: Mac Pro 6,1, llama.cpp, FirePro D700, Vulkan, Ubuntu](https://matthewgribben.com/blog/mac-pro-6-1-llama-cpp-firepro-d700-vulkan-ubuntu): D700 Vulkan setup, layer split, thread count, benchmark numbers.
- [Omarchy manual: Mac support](https://omarchy.org/manual/mac-support/#installing-on-an-intel-mac): boot procedure for Intel Macs.
- [llama.cpp server README](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md): router mode, presets, MoE offload, API key, Anthropic-compatible endpoint.
