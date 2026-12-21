# TrashCan AI

![TrashCan AI: local LLMs on a 2013 Mac Pro](docs/assets/social-preview.png)

**[User manual](docs/user-manual.md)** · **[Administrator manual](docs/administrator-manual.md)** · [Omarchy tmux reference](docs/administrator-manual.md#appendix-a-tmux-command-reference-for-omarchy-linux)

A 2013 Mac Pro ("trash can", MacPro6,1) repurposed as a local LLM machine running Omarchy Linux, with llama.cpp on both FirePro D700 GPUs through Vulkan.

**Use:** desktop and LAN model server, powered on when needed. Workloads: best-possible answer quality, document Q&A (RAG), coding help, and summaries and meeting notes from transcripts and email threads.
**Clients:** Open WebUI in the browser, a command-line helper, and agent tools. Day-to-day access is from a Windows PC (PowerShell over SSH, browser).
**Status (2026-12-20):** Setup complete, in normal use. Firmware 481.0.0.0.0, Omarchy 4.6.1, kernel 7.3.8-4-omarchy, llama.cpp b13120.

| Tier | Model | Reading input | Writing | Use for |
|---|---|---|---|---|
| `fast` | Qwen3.5-4B, thinking off, tensor split | 450 tok/s | 28.1 tok/s | Titles, summaries, rewording. Not facts |
| `code` | Qwen3.5-9B, thinking off, tensor split | 253 tok/s | 24.2 tok/s | Code, agent loops (OpenCode) |
| `code-think` | Qwen3.5-9B, thinking on | same | same | Harder coding problems |
| `quality` | Qwen3.6-35B-A3B, thinking on, experts in RAM, 2048 micro-batch (D19) | 153 tok/s | 14.8 tok/s | Facts, document Q&A, best answers |
| `quality-next` | Qwen4-35B-A3B, thinking on, experts in RAM, MTP, 32K context, 4096 micro-batch (trial, D15, D16, D18, D19) | 141 tok/s | 13.0 tok/s | Same as `quality`; thinks less, so answers arrive sooner. Best results in the notes pipeline |

A 5,360-token prompt takes about 23 s to read on `code` and 35 s on `quality` (63 s before D19), 38 s on `quality-next`. Live telemetry: http://trashcan:8090 (Phase 8.8), including context use, MTP acceptance, which models are held in RAM, and a log of recent requests that flags any answer cut off by a limit. Peak 66 C under benchmark load. Phase-by-phase history is in `docs/hardware.md`.

**Notes pipeline (Phase 10):** `scripts/notes-pipeline.sh` turns a transcript or email thread into a summary or 10-section PMO notes where every decision, action and risk carries a quote, and a script (not a model) checks that each quote was said by the person it is attributed to. On a sanitized 30-minute meeting, `quality-next` writes checked notes in about 10 minutes (20 minutes before Phase 11), with 98 to 100% of items verified and no quote given to the wrong speaker. Inputs stay in a git-ignored `private/` folder.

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
|    fast (Qwen3.5-4B) | code / code-think (Qwen3.5-9B):      |
|      tensor split, both GPUs on every layer (D14)           |
|    quality (Qwen3.6-35B-A3B) | quality-next (Qwen4, MTP):   |
|      layer split, experts in RAM (D11, D16)                 |
|  llama-server embed :8081 (nomic-embed, CPU) for RAG        |
+-------------+----------------------------+------------------+
| Vulkan/RADV |                            | CPU path         |
| D700 #0 6GB | <-- tensor / layer -->     | 12C/24T, THP,    |
| (+ display) |              D700 #1 6GB   | 64 GB DDR3       |
+-------------+----------------------------+------------------+
|  Omarchy (Arch + Hyprland), kernel 6.19+ (amdgpu), Mesa     |
|  systemd: trashcan-tune, -fan, -sensord, -dash,             |
|           llama-server, llama-embed                         |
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
| 9 | [Update 2026-12: tensor split, flash attention, trial models](docs/09-update-2026-12.md) | Claude Code over SSH | [x] 2026-12-20 (Qwen4 trial open, D15) |
| 10 | [Notes pipeline with attribution check](docs/10-notes-pipeline.md) | You, on the Mac Pro | [x] 2026-12-20 |
| 11 | [quality-next performance: tuning and faster meeting notes](docs/11-quality-next-performance-assessment.md) | Claude Code over SSH | [x] |
| 12 | [Dashboard: history, energy, benchmark comparison](docs/12-dashboard-recommendations.md) | Claude Code over SSH | [ ] |

Also: [Decisions and deferred items](docs/decisions.md), [Benchmarks](docs/benchmarks.md), [Hardware record](docs/hardware.md).

**Working method:** Phases 0 to 2 are done by hand, because there is no working OS yet or the display may break. From Phase 3 on, run Claude Code on the Mac Pro over SSH inside this repo. `CLAUDE.md` gives it the hardware limits and safety rules. Every config change is committed here, so the repo is the record of how the machine is built.

## Repo layout

```
docs/       The guide (one file per phase), decisions, benchmarks, hardware record
config/     Files installed onto the machine: router presets, systemd units,
            SSH server settings, tuning script, fallback modprobe options, pinned llama.cpp version
scripts/    verify-gpu.sh, build-llama.sh, install-llama.sh, download-models.sh,
            bench.sh (llama-bench, ttft, write), ppl-check.sh, compare-answers.sh,
            summarize-test.sh, notes-pipeline.sh, notes/ (clean, check, meeting steps), ask
prompts/    Prompts for the notes pipeline (email summary, meeting extract and compose)
dashboard/  Telemetry dashboard: sensord.py (root helper), dash.py (web, port 8090), trashcan-top
clients/    Open WebUI quadlet and settings, OpenCode example, local Claude Code wrapper,
            Windows files (SSH config template, ask.ps1)
```

Not in git: model files, API keys, Open WebUI data, and `private/` (sanitized work text and model outputs).

## Deferred

The Mac Pro Omarchy plugin, remote access from outside the home, OpenCode on Windows. A smaller Qwen4 quant (Phase 11.6, deferred: writing is CPU-limited, so the gain is uncertain). Open: promote or remove `quality-next` after its trial week (D15). Details in [docs/decisions.md](docs/decisions.md).

## License

MIT. See [LICENSE](LICENSE).

## Sources and credits

- [devwithzachary/TrashCanAI](https://github.com/devwithzachary/TrashCanAI) (GPL-3.0): router presets, tuning (THP, governor, GPU power level, fan floor), tiered model strategy, and the tensor split idea tested in Phase 9. Referenced only; no code copied.
- devwithzachary YouTube videos: "I Turned a £200 Trash Can Mac Pro Into a Linux AI Server in 2026" (Part 1) and "Gemma 4, Qwen 3.6 & Qwen 4 on a £200 Trash Can Mac Pro" (Part 2): benchmark numbers on dual D500s for tensor split, flash attention and MoE models.
- [Matthew Gribben: Mac Pro 6,1, llama.cpp, FirePro D700, Vulkan, Ubuntu](https://matthewgribben.com/blog/mac-pro-6-1-llama-cpp-firepro-d700-vulkan-ubuntu): D700 Vulkan setup, layer split, thread count, benchmark numbers.
- [Omarchy manual: Mac support](https://omarchy.org/manual/mac-support/#installing-on-an-intel-mac): boot procedure for Intel Macs.
- [llama.cpp server README](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md): router mode, presets, MoE offload, API key, Anthropic-compatible endpoint.
