# Decisions log

Each entry: what was decided, why, and what would make us revisit it. Add new entries at the bottom.

---

## D1. Omarchy instead of Ubuntu Server (2026-12-08)

**Decision:** Omarchy 4.6 (Arch + Hyprland).
**Why:** The machine is used both as a desktop and as a local model server. A current kernel (6.19+) puts the D700s on `amdgpu` by default, and Arch ships current Mesa/RADV.
**Trade-offs accepted:** Desktop-first distribution, rolling updates on an old GPU, mandatory disk encryption (passphrase at every boot). Both inspiration sources used Ubuntu, so the Omarchy path is less tested on this hardware.
**Revisit if:** GPU stack breaks repeatedly after updates, or the machine becomes headless-only.

## D2. llama.cpp with Vulkan (RADV), built on the machine (2026-12-08)

**Why:** ROCm dropped GCN 1.0, so Vulkan is the only GPU path. The CPU lacks AVX2, so prebuilt binaries crash. Omarchy 4.6's built-in local model catalog does not support this hardware.
**Revisit if:** A maintained package or prebuilt binary supports AVX-only CPUs with Vulkan.

## D3. Router with one model loaded at a time, three chat tiers (2026-12-08)

**Decision:** `fast` (Qwen3.5-4B), `code` (Qwen3.5-9B), `quality` (Qwen3.6-35B-A3B, experts on CPU), `--models-max 1`.
**Why:** 6 GB per card; two models never fit together. Tiers trade speed for quality per request.
**Revisit if:** Benchmarks show a better fit, or a new model family runs well on this build.

## D4. Separate CPU embedding server on port 8081 (2026-12-08)

**Why:** Keeps RAG from swapping the chat model out of VRAM for every question.

## D5. Machine runs on demand; sleep disabled (2026-12-08)

**Why:** Suspend/resume is unreliable on this Mac under Linux. Full power-off avoids idle power draw (~250 to 300 W under load).

## D6. Hybrid workflow with Claude Code from Phase 3 (2026-12-08)

**Why:** Phases 0 to 2 happen before a working OS exists, or when the display may break. From Phase 3 on, an agent that can run commands saves the most time. Work over SSH, permission prompts on, snapshot before system changes.

## D7. Private repo; TrashCanAI referenced, not copied (2026-12-08)

**Why:** The TrashCanAI repository page shows no license, so its scripts are used as a reference only. Repo stays private until hostnames and IPs are cleaned out.
**Update (2026-12-19):** TrashCanAI added a GPL-3.0 license on 2026-11-30. We still copy no code from it, only ideas and published numbers, so its license does not apply to this repo. This repo is now public under the MIT license (`LICENSE`). If code is ever copied from TrashCanAI, that code (and the repo) would have to be GPL-3.0.

## D8. Update firmware through Monterey before the wipe (2026-12-08)

**Decision:** Add Phase 0.0: upgrade Mojave to Monterey 12.7.x only to flash the latest firmware, then install Omarchy.
**Why:** The hardware report showed macOS Mojave 10.14.6 and Boot ROM 132.0.0.0.0. Firmware for this model is only updated by Big Sur or Monterey installers, and Monterey owners report 4xx versions, with reports of fixed stability problems. After Omarchy is installed, a firmware update would need a macOS reinstall. Replaces the earlier "no Monterey installer" choice, which assumed the Mac was already on Monterey.
**Outcome (2026-12-08):** Done. Monterey 12.7.6 installed, firmware now 481.0.0.0.0. Hardware unchanged after the update (both D700s, 64 GB, SSD SMART Verified, POST passed).

## D9. Temperature-based fan floor service (2026-12-09)

**Decision:** Add `trashcan-fan.service`: every 5 seconds, set the fan's minimum speed from the hottest CPU core or GPU temperature (1300 RPM at 60 C or below, rising to 1900 RPM at 85 C). Speeds up at once, slows down 50 RPM per check. Only the minimum is set, so the SMC stays in control.
**Why:** In the first 10-minute CPU stress test the fan stayed at the 1300 RPM floor while the hottest core reached 83 C and the idle GPUs reached 77 C. The SMC did not raise the fan. CPU and GPUs share one heatsink and fan, and the quality tier loads both.
**Options considered:** a fixed higher floor (louder at idle, no response to heat); `mbpfan` (AUR, built for MacBooks).
**Outcome (2026-12-09):** Retest passed. Fan peak 1684 RPM (was 1301), hottest core 76 C (was 83), GPU edge 70 C (was 77).
**Revisit if:** combined CPU and GPU load in Phase 7 pushes temperatures past 85 C at full fan, or noise is a problem (adjust `T_LOW` / `T_HIGH`).

## D10. Thinking off by default for fast and code, on for quality (2026-12-09)

**Decision:** `reasoning-budget = 0` for the `fast` and `code` presets; `quality` keeps thinking on. New preset `code-think` (same model as `code`, thinking on) for harder coding problems.
**Why:** Hand tests in Phase 5 (llama.cpp b13120, prompt "In two sentences, what is a Mac Pro 6,1?"):

| Tier | Thinking | Tokens | Time | Gen tok/s | Accuracy |
|---|---|---|---|---|---|
| fast (Qwen3.5-4B) | off | 68 | 2.6 s | 25.7 | Mostly wrong (year, shape, generation) |
| code (Qwen3.5-9B) | off | 70 | 3.7 s | 18.6 | Several errors (year, shape, cores) |
| code (Qwen3.5-9B) | on | 3,205 | 3.0 min | 17.5 | Mostly right |
| quality (Qwen3.6-35B-A3B) | on | 1,706 | 2.0 min | 14.4 | Best: 2 invented details |

With thinking on, a two-sentence answer from `code` took 3 minutes, too slow for agent loops and everyday use. With thinking off, answers are fast but the small models make up facts. So: `fast` for titles, summaries and rewording given text, never facts; `code` for code and agent loops; `quality` (or RAG) when facts matter.
**Per-request switch tested (2026-12-18):** `chat_template_kwargs: {"enable_thinking": true}` on a `code` request is ignored (0 thinking, 4 tokens), so the server setting wins and `code-think` stays.
**Revisit if:** a later llama.cpp version lets a request override the preset.

## D11. Keep all quality-tier experts in system RAM (n-cpu-moe 99) (2026-12-19)

**Decision:** No change. `quality` keeps `n-cpu-moe = 99`.
**Why:** Phase 7.3 experiment, `llama-bench` (2 runs each), Qwen3.6-35B-A3B UD-Q4_K_M, llama.cpp b13120:

| n-cpu-moe (layers with experts in RAM) | pp512 (reading) | tg128 (writing) |
|---|---|---|
| 99 (all, current) | **86.3** | 16.0 |
| 30 | 67.0 (-22%) | 16.8 (+5%) |
| 24 | 58.4 (-32%) | 9.9 (-38%) |
| 18 | 54.8 (-37%) | 8.7 (-46%) |

Moving experts onto the D700s made reading input slower at every step, and writing collapsed from 24 down. Likely reasons: the GCN 1.0 Vulkan path has no fp16 or integer-dot support, so the 12-core CPU handles expert math about as well; and the sharp drop at 24 suggests GPU memory spilling over into system memory across PCIe without an error. Reading speed matters most here (RAG, agents), so the 5% writing gain at 30 is not worth a 22% reading loss.
**Revisit if:** a llama.cpp or Mesa update changes Vulkan performance on GCN 1.0.

## D12. Telemetry dashboard: root sensor helper plus unprivileged web dashboard (2026-12-19)

**Decision:** Build our own dashboard (web page on port 8090 plus `trashcan-top`), with 24 h history, power included, LAN access without a key, started at boot. Split into `trashcan-sensord` (root, no network: SMC power, RAPL, radeontop) and `trashcan-dash` (DynamicUser, reads the helper's JSON and normal sysfs files).
**Why:** Probe (`docs/probe/telemetry-probe-2026-12-19.txt`) showed: the SMC reports system, GPU, CPU and memory power (idle: system about 167 W, GPUs 107 W, CPU 35 W, memory 9 W); RAPL works but is root-only; `gpu_busy_percent` is not supported on GCN 1.0; router `/metrics` needs `?model=` and can load that model. Splitting keeps root code off the network. TrashCanAI's `trash-top` inspired it but has no license, so nothing was copied.
**Fix (2026-12-19):** first install showed "Writing now" at 0 during answers and a single spike at the end. Cause: `/metrics` counters update only when a request finishes. Live speed now comes from `/slots?model=<loaded>` (`next_token[0].n_decoded`, `n_prompt_tokens_processed`, per `id_task`).
**First real readings (2026-12-19, quality answering):** system 260 W (peak about 290 W, idle about 150 to 170 W), GPUs 137 W (idle 107 W), CPU package 87 W by both SMC and RAPL, CPU 70 C, GPU 69 C, fan 1526 RPM, GPU busy 24 to 28%.
**Open question (resolved by D13):** the GPUs drew about 107 W at idle with power level forced to `high`.
**Revisit if:** the SMC power keys change or read wrong after a firmware or kernel change.
**Update (2026-12-20):** added context use, MTP acceptance, preset line, models held in RAM, a log of the last 20 requests with cut-off detection, and fan RPM on its own axis. The request log uses the exact end-of-request lines from llama-server's log. A KV cache size row was dropped because llama.cpp does not log it at the normal level. The root helper now also reads llama-server's log (numbers only) and runs `fincore`, so the web part stays unprivileged and gets no access to the system log.

**Update (2026-12-20, Phase 12.1):** finished requests are now kept 90 days in SQLite under the dashboard's own state directory, with energy per request; numbers only, no text. The web part stays unprivileged.

## D13. GPU power level auto instead of high (2026-12-19)

**Decision:** `trashcan-tune.sh` sets `auto` (was `high`).
**Why:** `scripts/power-level-test.sh` (idle 60 s averages from the dashboard; `llama-bench` 2 runs):

| Measure | high | auto |
|---|---|---|
| Idle system power (SMC) | 152 W | **70 W** |
| Idle GPU power (SMC) | 106 W | **24 W** |
| Idle hottest GPU | 59 C | 53 C |
| code pp512 / tg128 | 147.5 / 19.7 | 147.5 / 19.7 |
| quality pp512 / tg128 | 86.3 / 16.0 | 84.8 / 15.1 |

The machine spends most of its running time waiting between questions, so 82 W saved at idle outweighs about 1 tok/s on `quality` writing. In `quality` the GPUs pause while the CPU runs the experts and clock down in between; `code` keeps them busy and is unaffected.
**Options considered:** keep `high`; switch to `high` only while `quality` is loaded (extra watcher service for about 1 tok/s).
**Revisit if:** the `quality` slowdown is noticeable in use, or a driver update changes the result. Undo: `GPU_LEVEL=high` in the script.

## D14. Tensor split for fast and code; quality stays on layer split (2026-12-19)

**Decision:** `fast`, `code` and `code-think` use `split-mode = tensor` with `flash-attn = on`. `quality` keeps `split-mode = layer`, with flash attention left on llama.cpp's "auto" (not set in the presets).
**Why:** Phase 9 tests (llama-bench pp512 / tg128, b13120, power level auto):

| Tier | Layer, FA off | Layer, FA on | Tensor, FA on |
|---|---|---|---|
| fast | 273 / 27.5 | 267 / 26.2 | **450 / 28.1** |
| code | 147 / 19.6 | 146 / 18.9 | **253 / 24.2** |
| quality | **86 / 14.8** | 85 / 13.8 | 78 / 11.6 |

Tensor split lets both GPUs work on every layer at once: reading +65% (fast) and +72% (code), writing +24% on code. For `quality` most work is on the CPU (experts in RAM), and splitting the small GPU part adds traffic between the cards, so it is slower. In llama-bench, flash attention alone was 1 to 7% slower on every tier, so D14 first set it to "off" for layer split. That was wrong for the server: see Verified. A perplexity check (`scripts/ppl-check.sh`) gave the same score as the baseline for every setup (within 0.16%), so the faster setups compute correctly on GCN 1.0.
**Verified (2026-12-19, `bench.sh ttft`, 5,360-token prompt):** code 28.1 s to 22.9 s (reading 190 to 233 tok/s, writing 17.9 to 22.8). quality 62.6 s to 68.3 s (85 to 78 tok/s). Flash attention does not explain the quality change: at depth 4096, off 77.4 / 14.3 and on 76.7 / 13.8. A run with the GPUs on power level "high" gave 67.3 s, so D13 is not the cause either. With `flash-attn = auto` again, quality took 62.2 s (86 tok/s), the same as Phase 7. In the server, "auto" also turns on other internal speed-ups (such as a fused KV-cache read) that llama-bench does not show. Lesson: judge flash attention with `bench.sh ttft`, not only with llama-bench. No memory errors with tensor split and 32k context. llama.cpp logs `llama_params_fit is not implemented for SPLIT_MODE_TENSOR`: it skips its automatic fit-to-VRAM step, so a tensor-split model that does not fit fails to load instead of getting a smaller context.
**Source:** idea from TrashCanAI Part 2 (D500s). Our gains on the D700s are larger for reading.
**Undo:** revert this commit, install `models.ini` again, restart `llama-server`.

## D15. Qwen4-35B-A3B on trial as `quality-next`; Gemma 4 and Maple dropped (2026-12-20)

**Decision:** Add Qwen4-35B-A3B (UD-Q4_K_M, 35 GB in 2 parts) as a fifth tier, `quality-next`, next to `quality`. Use both for about a week, then either promote Qwen4 to `quality` or remove it. Gemma 4 26B-A4B and Maple Preview 20B were tried and are removed.
**Why:** Phase 9 speed tests (llama-bench pp512 / tg128, hybrid with experts in RAM unless noted):

| Model | Reading / writing | Correctness check |
|---|---|---|
| quality (Qwen3.6-35B-A3B) | 86 / 14.8 | OK |
| Qwen4-35B-A3B | 89 / 12.0 (CPU only 80 / 9.0) | OK |
| Gemma 4 26B-A4B | 90 / 12.4 (CPU only 80 / 12.0) | CHECK (2.8% between flash attention off and on) |
| Maple Preview 20B, on GPUs | 346 / 42.7 layer split; 539 / 32.1 tensor split | OK |

Answer comparison (`scripts/compare-answers.sh`, 5 questions, `docs/compare/answers-2026-12-19-2249.md`): Qwen4 gave the best code and facts answers, solved the puzzle, and followed the JSON format. It thinks about 9 times less than `quality`, so its 5 answers took 303 s against 902 s, even though it writes about 20% slower. Gemma's answers were sound (so its CHECK flag is not a sign of wrong results) but no better than `quality`, and slower. Maple was 10 times faster than `quality` but made real mistakes: a failing test in its code, a wrong sum in the puzzle, and a wrong statement in the summary.
**Why a trial, not a swap:** 5 questions is a small sample, and `quality` serves RAG and the hardest work. Qwen4's llama.cpp support is marked experimental (`qwen4exp`), so a future upgrade may change or break it. It also uses about 33 GB of RAM against 21 GB.
**Verified (2026-12-20):** `bench.sh ttft quality-next`, 5,373-token prompt: 59.6 s (90 tok/s), against 62.2 s for `quality`. Writing after a long prompt: 10.4 tok/s against 14.3, so long RAG answers are where `quality` may still win.
**Trial evidence (2026-12-20):** summarization test on a sanitized email thread (`scripts/summarize-test.sh`, scores in `docs/benchmarks.md`): quality-next 5.5 / 6 in 98 s, quality 4 / 6 in 182 s.
PMO meeting notes test on a sanitized 30-minute transcript: quality-next more complete and more accurate (2 errors against 4), but took 949 s against 533 s, because it writes slower on long input and writes more.
**Promote when:** a week of normal use (Open WebUI, RAG, OpenCode) shows no worse answers, plus a passing `./scripts/bench.sh ttft quality-next` and a RAG check. Promotion: point the `quality` links at the Qwen4 files, remove the `quality-next` preset, record the result as a new decision (D20 or the next free number; D19 is reserved for the Phase 11 tuning result).
**Undo:** remove the `[quality-next]` preset, install `models.ini`, restart `llama-server`, delete the model folder (ask first, rule 2).

## D16. Multi-Token Prediction on for quality-next; n-gram table pinned to the SSD (2026-12-20)

**Decision:** `quality-next` (Qwen4-35B-A3B) runs with `spec-type = draft-mtp`, `spec-draft-n-max = 2` and `lazy-mode = on`. The test preset `quality-next-mtp` is removed.
**Why:** Qwen4 has a small Multi-Token Prediction head inside its GGUF. It drafts the next tokens and the main model checks them in one pass, so output is unchanged and only speed differs. `./scripts/bench.sh write` (700 tokens written):

| Prompt | Without MTP | With MTP | Drafts accepted |
|---|---|---|---|
| Short | 11.3 tok/s | 13.0 tok/s | 59% (378 of 641) |
| About 4,000 tokens | 10.4 tok/s | 12.0 tok/s | 56% (370 of 656) |

About 15% faster on both, no memory errors. The gain is smaller than the 1.3x Unsloth reports on GPUs that hold the whole model, because our experts are in DDR3 and each drafted token can route to different experts. `lazy-mode = on` keeps the 11.5 GB n-gram ("engram") table on the SSD and reads its rows on demand; llama.cpp's "auto" default already did this for tensors over 4 GiB, so this only makes it explicit.
**Not tested:** draft length 1 (higher acceptance, fewer tokens per step). Unsloth found 2 best on their hardware.
**Undo:** remove the three lines from `[quality-next]`, install `models.ini`, restart `llama-server`.

## D17. Keep 64 GB of RAM at 1866 MHz; do not upgrade to 128 GB (2026-12-20)

**Decision:** Keep the current 4 x 16 GB DDR3-1866 ECC. Do not install 4 x 32 GB (128 GB), and do not buy a second Mac Pro 6,1 with 128 GB (offered for about $600) for speed.

**Why, in one sentence:** 64 GB is already enough for every model we use, and on this 12-core Mac Pro 128 GB would make the memory run less than half as fast. (The original reasoning also said memory speed limits the best tiers; a later measurement showed it does not. See the correction below.)

**1. 128 GB is slower on a 12-core Mac Pro.** The only way to reach 128 GB is four 32 GB modules. With those, the memory controller lowers the memory clock. OWC's product note for its 128 GB kit: 32 GB modules run at 1066 MHz with the 4-, 6- and 8-core CPUs and at **800 MHz with the 12-core (E5-2697 v2)**, which is our CPU ([OWC 128 GB kit note](https://www.macupgrades.co.uk/store/products/1134); same wording on the [Avid forum, quoting OWC](https://duc.avid.com/showthread.php?t=407617)). The same note says 32 GB modules are only recommended if you need more than 64 GB. Apple's own maximum is 64 GB at 1866 MHz ([Apple, HT6054](https://support.apple.com/en-gb/HT6054)).

| | Today: 4 x 16 GB | 128 GB: 4 x 32 GB |
|---|---|---|
| Memory speed | 1866 MT/s | 800 MT/s |
| Theoretical bandwidth (4 channels x 8 bytes) | about 60 GB/s | about 26 GB/s (-57%) |

**2. Memory speed is what limits our best tiers.** `quality` and `quality-next` keep their expert weights in RAM (D11). To write each token, the CPU has to read the active experts from RAM, so writing speed follows memory bandwidth. MTP (D16) gave only +15% here, not the 1.3x seen on GPU-only systems, for the same reason: the bottleneck is reading RAM. `fast` and `code` run fully on the GPUs and do not depend on system RAM speed.

**3. 64 GB is already enough.** On 2026-12-20 the dashboard showed 7 to 9 GiB of RAM in use by programs and about 55 GiB holding model files in the page cache: `quality` (21 GB) and `quality-next` (35 GB) were both held in RAM at once, at 100% and 73 to 98%, so switching between them takes seconds, not minutes. Page cache is not a shortage: Linux frees it the moment a program needs the memory. Nothing we run today is short of RAM.

**Estimated effect of 128 GB at 800 MHz** (worked out from memory bandwidth, not measured; the direction is certain, the size is an estimate):

| Tier | Today | With 128 GB | Change |
|---|---|---|---|
| `quality` writing | 14.8 tok/s | about 8 tok/s | about -45% |
| `quality-next` writing (with MTP) | 13.0 tok/s | about 7 tok/s | about -45% |
| `quality` / `quality-next` reading prompts | 86 / 89 tok/s | about 60 to 75 tok/s | about -15 to -30% (partly limited by compute) |
| `fast`, `code` | unchanged | unchanged | runs on the GPUs |
| Model switching | seconds | seconds | no gain: both large models already fit |
| A 30-minute meeting in the notes pipeline (`quality-next`) | about 20 min | about 30 to 35 min | slower |

What 128 GB would add: room for models of about 60 to 100 GB (for example MoE models well above 100B parameters). They would run, but at an estimated 3 to 6 tok/s at 800 MHz, which is too slow for our daily use.

**Options considered:**

| Option | Cost | Result | Verdict |
|---|---|---|---|
| A. Keep 64 GB at 1866 MHz | $0 | Fastest for every model in use | **Chosen** |
| B. Buy a 128 GB kit for this machine | Used kits were listed around $90 to $110 (eBay, 2026-12-20) | About half the writing speed on the best tiers; only useful to try much larger models | Not now. If larger models are ever wanted, this is the cheap way to test, keeping the 16 GB modules to swap back |
| C. Buy a second Mac Pro 6,1 with 128 GB (about $600) | $600 plus about 70 W idle power | Same 800 MHz limit for its own large models. Real value only as a second server (two models at once, no switching) or for spare parts. Joining the two machines to run one model over 1 Gb Ethernet is possible in llama.cpp but slow | Not for speed. Reconsider only if waiting for one model at a time becomes a real bottleneck |

**Correction (2026-12-20, Phase 11.1 measurement):** reason 2 above was wrong. Memory controller counters (`scripts/membw.sh`) show `quality-next` uses only 8 to 9.5 GB/s while writing, against 31 to 35 GB/s this memory measurably delivers (STREAM-style copy and triad, 12 threads). Writing is limited by the CPU (quantized math with AVX only, plus the GPU/CPU hand-off at each layer), not by memory bandwidth. So the estimate of about -45% writing with 128 GB was too pessimistic. At 800 MHz the measurable bandwidth would be roughly 13 to 15 GB/s (same efficiency as today), still above what writing uses, but closer to it and with slower memory access; a slowdown of about 5 to 20% is more likely. This is an estimate, not a measurement. **The decision stands, for a different main reason:** 64 GB already holds every model we use at once (reason 3), so 128 GB would buy nothing today and still risks some slowdown.

**Revisit if:** we want a model that does not fit in 64 GB together with the operating system, or one model at a time becomes the main source of waiting. In either case, measure first: install a 128 GB kit, run `./scripts/bench.sh quality` and `./scripts/bench.sh write quality-next`, and compare with the numbers above before deciding.
**Undo:** nothing was changed.

## D18. quality-next: 32K context; no MoE GPU cache; stay on layer split across both GPUs (2026-12-20)

**Decision:** `quality-next` uses `ctx-size = 32768`. The MoE GPU cache (`moe-cache-mib`) is not used. Layer split across both GPUs stays. MTP (D16) stays, although it makes long-prompt reading about 6% slower.
**Why:** Phase 9.8 test (`bench.sh write`, 700 tokens; `bench.sh ttft`, 5,373-token prompt; all variants with MTP):

| Variant | Writing, short prompt | Writing, ~4K prompt | Long prompt read |
|---|---|---|---|
| quality-next, 16K | 13.0 tok/s (D16) | 12.0 tok/s (D16) | 63.1 s |
| 32K context | 13.1 | 11.6 | 63.1 s |
| 32K + 2 GB MoE cache | 7.9 | 6.9 | 63.4 s |
| 32K + 4 GB MoE cache | 10.5 | 9.9 | 62.6 s |
| 32K, one GPU (`split-mode none`, Vulkan1) | 13.6 | 12.1 | 60.8 s |

- **32K context** costs nothing measurable and leaves room for long notes-pipeline runs, which reached 96% of 16K.
- **MoE GPU cache** made writing 20 to 40% slower. Same finding as D11: on these GCN 1.0 GPUs (no fast integer dot product), running experts on the GPU and copying them over PCIe costs more than reading them from DDR3. A larger cache was less bad (fewer copies) but never better than no cache. Suggested by an outside tuning guide; not suitable for this hardware.
- **One GPU** was about 4% better on every measure: consistent but below the 10% bar, and it would put all GPU load and heat on one card.
- **MTP and reading:** the same prompt took 59.6 s before MTP (D15) and 63.1 s with it, about 6% slower reading, against 15% faster writing (D16). Summaries and notes spend most of their time writing, so MTP stays.
**Undo:** set `ctx-size = 16384` in `[quality-next]`, install `models.ini`, restart `llama-server`.

---

## Deferred items

| Item | Why deferred | Trigger to revisit |
|---|---|---|
| Qwen4-35B-A3B (released 2026-12-04) | Too new; llama.cpp and Vulkan support on GCN 1.0 unproven. Same size class as the `quality` tier | On trial as `quality-next` since 2026-12-20 (D15) |
| Mac Pro Omarchy plugin (nomdelasociete/omarchy-mac-pro-2013) | Runs a root helper, very low adoption, not needed for the core goal | If display or Wi-Fi problems show up on the desktop side |
| YouTube source (video ID IDbTaNZjEfA) | Could not be read by the research tools | Covered 2026-12-19: transcripts of both devwithzachary videos (Part 1 and Part 2) were read for Phase 9 |
| Remote access from outside the home (for example Tailscale) | Not needed now | If the machine needs to be used away from home |
| OpenCode on Windows | Works on the Mac Pro; OpenCode does not document a Windows config path yet | When agent work on Windows files is needed |
| Separate disk area (btrfs subvolume) for `/srv/llm/models`, outside snapshots | Chosen 2026-12-19: leave as is (option A). A far rollback removes the models (about 10 min to re-download); replaced models keep using disk space until their snapshots age out | If disk space gets tight, or after a rollback that cost a re-download |
| Claude Code against the local models (`clients/claude-local.sh`) | Experimental; Claude Code prompts are very large for this machine | After Phase 7 shows prompt-reading speed |

## D19. Larger micro-batches for prompt reading on the quality tiers; MTP draft length stays 2 (2026-12-20)

**Decision:** `quality` reads prompts in micro-batches of 2048 tokens and `quality-next` in micro-batches of 4096 (llama.cpp default: 512). Threads stay at 12. MTP draft length stays at 2.

**Why:** Phase 11.1 showed writing is CPU-limited. Phase 11.2 looked for CPU settings that help:

| Test (5,360-token prompt, server) | Reading time | Reading speed |
|---|---|---|
| quality, micro-batch 512 (before) | 62.6 s | 85 tok/s |
| quality, micro-batch 2048 | **34.8 s** | 153 tok/s |
| quality-next, micro-batch 512 (before) | 63.3 s | 84 tok/s |
| quality-next, micro-batch 2048 | 40.6 s | 132 tok/s |
| quality-next, micro-batch 4096 | **37.9 s** | 141 tok/s |

With the experts in RAM, the CPU goes through the expert weights once per micro-batch. A larger micro-batch means fewer passes over the same weights for one prompt. The cost is larger GPU work buffers; both sizes loaded without memory errors.

**Rejected:**
- Thread counts other than 12: writing 11.0 to 12.0 tok/s for 6 to 16 threads (12 is within noise of the best); reading the same for 8 to 24.
- MTP draft length 1: 13.2 / 12.2 tok/s (short / long prompt) against 12.9 / 12.0 for length 2, about 2%, below the 10% bar set in advance. Length 3: 12.3 / 10.5, slower (acceptance fell to 42 to 49%).
- Micro-batch 4096 for `quality` was not tested; 2048 already gave the larger gain on that tier.

**Not changed:** writing speed (12 to 14 tok/s). Writing is one token at a time, so batch size does not affect it.

**Undo:** remove the `batch-size` and `ubatch-size` lines from both presets and reinstall `models.ini`.

**Update (2026-12-20, Phase 11.4):** the notes pipeline also changed. The model writes line IDs and short phrases instead of full quotes, the script builds all tables, and thinking caps are 800 per meeting part and 1,000 for the narrative (were 1,500 and 2,500). Meeting notes on `quality-next`: 1,176 s to about 600 s, with every item still checked against the transcript. Details in `docs/11-quality-next-performance-assessment.md`.

## D21. Keep 12 model threads for quality-next (2026-12-22)

**Decision:** no change. `quality-next` stays at 12 threads; the 10 and 11 thread test presets are removed.

**Why:** the monitoring overhead test (12.4) showed writing about 8% slower with the dashboard on at 12 threads, and no measurable slowdown at 10 or 11 threads, which pointed to core contention. The deciding test was the real workload: three cache-off runs of the reference meeting with 11 threads took a median of 624 s (623 to 641) against 637 s (617 to 646) with 12 threads. The 13 s difference is inside the run-to-run spread, and it comes mostly from fewer tokens written (7,839 against 8,194 median); the writing rate per token was the same. The rule agreed before the test was: adopt only if clearly under about 615 s. Reading was identical (141 to 142 tok/s).

**What this says about monitoring:** in the meeting workload the monitoring cost is small. The short overhead test probably overstated it (single 300-token writes vary by 5 to 12%).

**Undo / revisit:** if writing ever becomes sensitive to background load again (new services, browser on the Mac Pro), rerun `./scripts/overhead-test.sh` with 11 threads.

## D20. Promote Qwen4-35B-A3B to the quality tier; retire quality-next; delete Qwen3.6 (2026-12-22)

**Decision (owner):** `quality` now runs Qwen4-35B-A3B with the settings tested as `quality-next` (MTP draft 2, lazy-mode, 32K context, 4,096 micro-batch, 12 threads, experts in RAM). The `quality-next` name is retired everywhere (presets, scripts, manuals). Qwen3.6-35B-A3B, the previous `quality` model, is deleted from the Mac Pro.

**Why:** over the trial (D15, from 2026-12-19) Qwen4 gave the best code and facts answers in the 5-question comparison, thought about 9 times less than Qwen3.6 (answers about 3 times sooner), and produced the checked meeting notes for Phases 10 and 11: 0 wrong speaker since the check fix, 98.8 to 100% of items verified, owner review pass on three meetings. Reading is the same as Qwen3.6 after D19 (142 against 153 tok/s on long prompts); writing is a little slower per token (12.5 to 14 against 14.8 tok/s), which its shorter thinking more than makes up for.

**Trade-offs accepted:**
- No fallback model: rolling back means downloading Qwen3.6 again (about 21 GB) and restoring the old `[quality]` block from git history.
- Benchmark and request history before 2026-12-22 uses `quality` for Qwen3.6 and `quality-next` for Qwen4. The dashboard comparison shows the model file in each row's settings, so a Qwen3.6 row and a Qwen4 row under the same name are flagged as different.
- Open WebUI chats that used `quality-next` keep their text but need `quality` picked again.
- Disk space from the deleted files returns only when the Omarchy snapshots that still contain them rotate out (5 kept).

**Undo:** `git revert` the D20 commit, `./scripts/download-models.sh quality` after pointing it back at Qwen3.6, reinstall `models.ini`.

**D20 carried out (2026-12-22 20:50):** `quality` links point at the Qwen4 parts; the router lists fast, code, code-think and quality only; first reading test on the new `quality`: 37.6 s, 142 tok/s (Qwen4 values). Qwen3.6 folder and the `quality-next` links deleted; the space returns as the snapshots that still hold them rotate out.

**D20 post-switch check (2026-12-24):** perplexity on `quality` 4.666 (flash attention off) and 4.665 (on), consistent, so the new links load the full split model and compute correctly (not comparable with the 2026-12-19 score: the test text, this repo's docs, has changed). Answer comparison (`docs/compare/answers-2026-12-24-1013.md`): `quality` answered 4 of 5 questions faster than `code-think` (28 to 36 s against 68 to 229 s), all correct or defensible; one slip: in the D14 summary it reversed a before/after pair ("28 s down from 23 s", should be 28 to 23). Email pipeline on the sanitized thread: 145 s, 12 of 12 quotes OK. Open WebUI document test (`decisions.md` attached to a `quality` chat, 4 questions with known answers): all pass. D17, D13 and D20 answered with correct numbers and citations, including later corrections inside a section; asked about antivirus software, it said the document does not cover it and marked its general advice as its own. Model picker: fast, code, code-think, quality.

## D22. Remote access with Tailscale (2026-12-25)

**Decision (owner):** reach the Mac Pro away from home through Tailscale. Ports 22, 3000 and 8090 are allowed on the `tailscale0` interface only. Each travel device (Windows 11 laptop, iPhone) has its own SSH key. Key expiry is disabled for the Mac Pro and the travel devices. Doc: [13-remote-access.md](13-remote-access.md).

**Why:** no router change and no port open to the internet; clients for Windows and iPhone; nothing to maintain on the home network. Compared with a self-hosted WireGuard server (needs a port forward and dynamic DNS) and Cloudflare Tunnel (web pages only, and Open WebUI would face the internet).

**Trade-offs accepted:**
- Device sign-in depends on Tailscale's service. Traffic stays encrypted end to end.
- The model API (8080, 8081) stays home-network only, so tools that call it directly work only at home.
- A reboot or power cut leaves the machine waiting for the disk passphrase at its own keyboard. Remote unlock (SSH in the early boot stage) is deferred: it changes the boot image and needs another always-on device at home.

**Undo:** delete the three `on tailscale0` rules, `sudo tailscale down`, `sudo systemctl disable --now tailscaled`, `sudo pacman -Rns tailscale` (ask first, rule 2), remove the device keys from `~/.ssh/authorized_keys`, and remove the machines on the Tailscale web page.

**D22 carried out (2026-12-25):** Mac Pro, travel laptop and iPhone on the tailnet with key expiry disabled; three `on tailscale0` firewall rules; laptop and iPhone keys added. Tested from outside the house: iPhone on cellular (SSH, dashboard, Open WebUI) and laptop on the iPhone hotspot (same three), all pass.
