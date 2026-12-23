---
title: "TrashCan AI | quality-next performance assessment"
date: 2026-12-20
model: Qwen4-35B-A3B
updated: 2026-12-21
status: Phase 11 closed, repeatability checks recommended
repository: https://github.com/lyakov/trashcan-ai
---

# TrashCan AI performance assessment

## December 21 review

**Keep D19 and pipeline v2.** The practical ten-minute goal is close. Neither final run reached the strict 588-second threshold. Raw generation remains the larger unresolved performance constraint. The [agreed plan](#agreed-plan-2026-12-20) and implementation results below supersede the original experiment numbering.

| Matched test | Before | After | Interpretation |
|---|---:|---:|---|
| quality-next, 5,360-token read | 63.3 s | 37.9 s | 1.67× faster, 40.1% less time |
| quality, same read | 62.6 s | 34.8 s | 1.80× faster |
| quality-next generation | About 13 tokens/s | About 13 tokens/s | No demonstrated doubling |
| Checked notes, same meeting | 1,176 s | 612 and 590 s | 601 s median, 1.96× speedup, 13 s above target |

Use the [D19](decisions.md) matched timings for batch comparisons. The earlier 5,373-token test below is a separate reference. Keep [the current presets](../config/llama/models.ini) with 12 threads, 4,096-token microbatches for quality-next, 2,048 for quality and two draft tokens for quality-next. Draft length one gained only about 2%. Length three slowed generation.

Writing used 8–9.5 GB/s against 31–35.2 GB/s in the reference tests. This argues against sustained DRAM bandwidth saturation. CPU compute is the leading explanation, though those measurements alone cannot isolate individual kernels. Keep the smaller quantization and hardware purchases deferred.

### Recommended follow-up

1. **Confirm repeatability.** Run the same sanitized meeting five times with the current 800/1,000 thinking caps and a warm model. Record median, range, truncations and stage times. Report the strict target as reached only if the median is at most 588 seconds and quality holds. Also test two unseen meetings for generalization, reporting their times separately.
2. **Check coverage before reducing output.** The two runs verified 54/55 and 49/49 items with zero wrong speakers. One run exceeded the earlier 42–51 item range. Reconcile duplicates, missing decisions, owners and deadlines against a manually reviewed reference. Quote matching alone cannot detect omissions.
3. **Test the narrative first.** In the [590-second run](benchmarks.md), extraction took 358 seconds and narrative generation took 231 seconds. Hold extracted items fixed and compare the current prompt against one that omits facts already present in tables. Saving 13 seconds would bridge the observed median gap if other stages hold steady. Confirm any gain end to end.
4. **Separate writing experiments from workflow gains.** If generation still dominates after these checks, test one compatible smaller quantization against the current model using identical prompts and output limits. Retain the current model if speed gains come at the expense of factual coverage. Use the [dashboard validation plan](12-dashboard-recommendations.md) before interpreting small changes.

## Original proposal · December 20

**Original recommendation.** Keep the current 32K `quality-next` preset available as a control. Test CPU threads, prompt batching and draft length first. For meeting notes, move quote retrieval and report formatting into Python. Defer hardware purchases until these tests establish the limits of the current Mac Pro.

The repository has no demonstrated configuration that doubles both reading and writing speed. Cutting meeting processing time in half is a separate goal that may be achievable by generating fewer tokens. This assessment uses existing repository results. No new hardware tests were run.

## 1. Performance targets

Reading means processing input tokens. Writing means generating output tokens. Compare each result with the same workload and prompt length.

| Metric | Recorded baseline | Target for 2× speed |
|---|---:|---:|
| Reading, README summary | 89 tokens/s | 178 tokens/s |
| Reading, 5,373-token prompt | 85 tokens/s | 170 tokens/s |
| Writing, short prompt, 32K preset | 13.1 tokens/s | 26.2 tokens/s |
| Writing, long prompt, 32K preset | 11.6 tokens/s | 23.2 tokens/s |
| Time to process 5,373 input tokens | 63.1 s | 31.55 s |
| Checked notes for a 30-minute meeting | 19 min 36 s | 9 min 48 s |

The writing figures use the December 20, 15:51 benchmark with 700 generated tokens. The reading figures use the 16:05 prompt timing test and the README summary. The README rounds short-prompt generation to 13 tokens/s. Use the dedicated writing test for comparisons.

## 2. Likely bottleneck

The 2013 Mac Pro runs llama.cpp with two FirePro D700 GPUs through Vulkan. The current configuration assigns the mixture-of-experts calculations to the Xeon CPU, with expert weights in system RAM. CPU computation and DDR3 memory traffic are the first areas to investigate. The recorded speeds alone cannot distinguish the two.

The smaller GPU-resident models reach 450 tokens/s reading and 28.1 writing for Qwen3.5-4B, and 253 reading and 24.2 writing for Qwen3.5-9B. Model architecture and size also differ, so these comparisons cannot isolate the cost of CPU expert placement.

### Results already available

| Configuration | Long read, tokens/s | Short write, tokens/s | Long write, tokens/s |
|---|---:|---:|---:|
| 32K hybrid baseline | 85 | 13.1 | 11.6 |
| 2 GB dynamic expert cache | 84 | 7.9 | 6.9 |
| 4 GB dynamic expert cache | 85 | 10.5 | 9.9 |
| One GPU | 88 | 13.6 | 12.1 |

The one-GPU gain was roughly 4%. Both dynamic cache configurations reduced writing speed. Keep the two-GPU preset and 32K context. The project recorded similar speed at 16K and 32K, and long meeting notes nearly filled 16K.

## 3. Proposed Phase 11 experiments

### 11.1 Establish a repeatable baseline

Keep the production configuration intact. Record the llama.cpp build, model files, quantization, GPU placement, context length and sampling parameters. Start with the recorded b13120 build if it is still installed. Confirm available options with `llama-server --help`.

Use one warm-up and at least five measured runs per configuration. Alternate baseline and candidate runs to reduce thermal bias. Use fresh prompt contexts for raw reading tests and measure prefix reuse separately. Keep model loading outside inference timings and report it separately.

Record median and worst-case throughput, input and output token counts, elapsed time, draft acceptance, CPU temperature, GPU memory use, errors and truncated responses. Repeat the best candidate on a sustained meeting workload.

### 11.2 Tune CPU threads and prompt batches

First change generation threads while keeping prompt threads fixed. Then vary prompt threads and microbatch size. Use the combinations below as a screening matrix. Retest promising settings one variable at a time to identify what helped.

| Test | Generation threads | Prompt threads | Batch | Microbatch |
|---|---:|---:|---:|---:|
| A | 12 | Default | Default | Default |
| B | 8 | 12 | 2048 | 512 |
| C | 10 | 12 | 2048 | 512 |
| D | 12 | 16 | 2048 | 512 |
| E | 12 | 24 | 2048 | 512 |
| F | 10 | 16 | 4096 | 1024 |
| G | 8 | 24 | 4096 | 1024 |
| H | 12 | 12 | 1024 | 256 |

Example trial preset for test F, subject to available memory and build support:

```ini
[quality-next-test-f]
model = /srv/llm/models/quality-next-00001-of-00002.gguf
n-gpu-layers = 99
split-mode = layer
n-cpu-moe = 99
threads = 10
threads-batch = 16
batch-size = 4096
ubatch-size = 1024
parallel = 1
ctx-size = 32768
lazy-mode = on
spec-type = draft-mtp
spec-draft-n-max = 2
```

### 11.3 Tune multi-token prediction

The recorded two-token draft improved short writing from 11.3 to 13.0 tokens/s, about 15%. Long prompt processing slowed from 59.6 to 63.1 seconds. Recent 32K draft acceptance was 53–56%.

Compare MTP disabled with supported draft lengths from one through five using `spec-draft-n-max`. Confirm that the server actually uses the requested length. Measure reading, writing and total time for factual questions, code, Markdown and meeting extraction. Choose by elapsed time and answer quality. A high acceptance percentage alone does not prove a speed gain.

### 11.4 Compare expert quantization

Keep UD-Q4_K_M as the control. If compatible Qwen4 files are available, test Q4_K_S first, then Q3_K_L, Q3_K_M and IQ3_M. Confirm that the model parts, tokenizer and MTP head remain compatible. Treat two-bit variants as low priority.

If tooling permits, test reducing precision only for routed experts while preserving attention, routing, shared weights and the draft head. Smaller weights may reduce memory traffic, but extra decoding work can offset the gain. Reject any variant that loses material facts, introduces attribution errors or omits decisions.

### 11.5 Test static expert placement

Use startup logs to identify the actual layer count and free memory on each GPU. Test keeping one, then two, then three additional expert layers permanently on GPU by adjusting `n-cpu-moe` from the actual layer count. The existing value of 99 is an upper bound. Subtracting one from 99 may change nothing.

Verify the resulting placement in the logs and test at 32K context. Stop if allocations fail, desktop responsiveness suffers or sustained throughput drops.

### 11.6 Compare CPU builds

Check the existing build before recompiling. If equivalent native CPU settings are already active, skip this experiment.

```bash
lscpu
grep -m1 '^flags' /proc/cpuinfo
llama-server --version
```

From the same llama.cpp source revision, build a separate comparison binary.

```bash
cmake -S . -B build-native \
  -DCMAKE_BUILD_TYPE=Release \
  -DGGML_NATIVE=ON \
  -DGGML_VULKAN=ON \
  -DGGML_OPENMP=ON
cmake --build build-native -j 12
```

Compare the separate binary against the installed server with identical model settings. Retain the original binary for rollback.

### 11.7 Reuse document prefixes

Keep instructions and document text identical at the start of each request. Append the changing question last. Avoid changing timestamps in the shared prefix or switching models between questions.

Five complete reads at 63.1 seconds each cost 315.5 seconds. Perfect document-prefix reuse could save up to 252.4 seconds of document processing. Question processing and generation still take time. Verify cached-token counts and report repeat-query performance separately.

### 11.8 Reduce meeting report generation

The checked meeting run took 1,176 seconds and generated 15,070 tokens. It verified 42 items and 72 quotes. At an illustrative 13 tokens/s, generation alone would take about 1,159 seconds. Collect actual per-stage timings before attributing the full delay to generation.

1. Assign stable line IDs to cleaned transcript turns. Retain speaker and timestamp.
2. Ask the model for concise structured items with supporting line IDs.
3. Have Python retrieve exact quotes and verify the speaker against the transcript.
4. Send missing, ambiguous or mismatched references to a review section.
5. Ask the model to summarize verified items. Build the action, decision, risk and evidence tables in Python.
6. Check the assembled report for attribution, unsupported conclusions, numerical errors and missing topics.

Example extraction record:

```json
{
  "type": "action",
  "description": "Submit revised deployment plan",
  "owner": null,
  "source_lines": [142, 143],
  "due_date": null
}
```

At 13 tokens/s, 6,000 generated tokens require about 462 seconds. That leaves 126 seconds for all other work within the 588-second target. At 11.6 tokens/s, only 71 seconds remain. Measure prompt processing across every stage before fixing the output budget.

### 11.9 Validate the combined result

Run the best combination against the unchanged baseline. Do not add individual percentage gains together. Use the same sanitized meeting and additional unseen transcripts.

| Decision | Acceptance rule |
|---|---|
| Claim 2× long-prompt inference | Median fresh reading and long writing both reach twice their matched baseline in the same configuration |
| Claim 2× meeting speed | Checked meeting completes in 588 seconds or less with comparable coverage and accuracy |
| Preserve quality | Review facts, numbers, scope, owners, decisions and risks against the original source |
| Promote a preset | Retain 32K context, avoid truncation and confirm stable operation under sustained load |

A valid quote proves that the speaker said those words. It cannot establish that a summary interpreted them correctly. Compare the substance of all 42 reference items and 72 quotes, allowing equivalent wording and consolidation. Keep sanitized inputs and generated notes in the private directory. Publish only aggregate measurements.

## 4. Spending decision

Defer a 128 GB memory upgrade, a second identical Mac Pro and an SSD replacement for this speed goal. The project documents a memory-speed penalty for the proposed 128 GB configuration. A second host could serve separate requests, but the repository provides no evidence that it would halve single-request latency. Revisit hardware if both raw throughput targets remain mandatory after testing.

## Sources

- [TrashCan AI overview](https://github.com/lyakov/trashcan-ai)
- [Benchmark history](https://github.com/lyakov/trashcan-ai/blob/main/docs/benchmarks.md)
- [Model presets](https://github.com/lyakov/trashcan-ai/blob/main/config/llama/models.ini)
- [Hardware record](https://github.com/lyakov/trashcan-ai/blob/main/docs/hardware.md)
- [Decisions D15 through D18](https://github.com/lyakov/trashcan-ai/blob/main/docs/decisions.md)
- [Meeting notes pipeline](https://github.com/lyakov/trashcan-ai/blob/main/scripts/notes-pipeline.sh)
- [Attribution checks and limitations](https://github.com/lyakov/trashcan-ai/blob/main/docs/10-notes-pipeline.md)
- [llama.cpp MoE cache documentation](https://github.com/ggml-org/llama.cpp/blob/master/docs/moe-cache.md)

## Agreed plan (2026-12-20)

Reviewed against the repository's results and the llama.cpp b13120 source. The proposal above is kept as written; this section records what was agreed and why.

**Targets.** The formal target is **checked meeting notes in half the time (588 s or less) with the same accuracy**. 2x raw reading and 2x raw writing are stretch goals that are measured but not expected: writing is bound by the CPU reading experts from DDR3 with AVX only (no AVX2 or FMA), MTP is already on (D16), and every GPU offload variant was slower (D11, D18). Expected gains from tuning: about +10 to 25% writing and +10 to 30% reading. These are estimates; the steps below measure them.

| Proposal item | Position | Reason |
|---|---|---|
| 11.1 Repeatable baseline | Agreed, scaled | 3 runs to screen, 5 runs for finalists |
| 11.2 Threads and batches | Agreed, first tuning test | Threads were never screened on this machine; batch sizes untested. llama-bench varies `-t`, `-b`, `-ub` with comma lists; it has no separate prompt-thread setting, so that is checked on the server afterwards |
| 11.3 MTP draft length | Agreed for 1, 2 and 3 | Unsloth found 3 and 4 slower than 2; 5 not worth the time |
| 11.4 Expert quantization | Agreed, one variant behind a quality gate | Answer quality is the first priority. One smaller quant (Q4_K_S, or Q3_K_XL) must pass the notes pipeline and the 5-question comparison. Expert-only requantizing needs the full-precision source (over 40 GB): deferred |
| 11.5 Static expert placement | Not done | Already tested twice: experts on these GPUs are slower (D11 fixed layers; D18 cache, -20 to -40%) |
| 11.6 CPU build comparison | Not needed | `build-llama.sh` already uses `GGML_NATIVE=ON` (D2, verified); OpenMP is on by default |
| 11.7 Prefix reuse | Agreed as a usage rule plus one check | Prompt caching is already on; switching models clears it (one model loaded at a time) |
| 11.8 Line IDs and Python-built tables | Agreed, the main lever | Fewer tokens written in both steps; speaker attribution correct by construction. The risk moves to "cited the wrong line", so each item is still checked against its line |
| 11.9 Validation | Agreed | |
| 4. Spending | Agreed | Same as D17 |

### Steps

| Step | What | Run by | Changes the system |
|---|---|---|---|
| 11.1 | Per-stage timing in the notes pipeline; memory bandwidth reference and live counters (`scripts/membw.sh`) | Claude builds, you run about 10 minutes | Only if `perf` must be installed (snapshot first) |
| 11.2 | llama-bench screening: threads 6/8/10/12/16 (writing); batch and micro-batch (reading); best two confirmed on the server | You, about 1 hour | No |
| 11.3 | MTP draft length 1, 2, 3 | You, about 20 minutes | Test presets |
| 11.4 | Notes pipeline v2: line IDs, Python-built tables, model writes only the narrative; before and after on the same sanitized meeting | Claude builds, you run about 30 minutes | No |
| 11.5 | Apply the winners as D19; combined validation | Both | Presets (snapshot first) |
| 11.6 | One smaller quant behind the quality gate | You download 20 to 30 GB | Model files |

The quality-next promotion decision moves to D20.

### 11.1 Measure first

```bash
cd ~/trashcan-ai && git pull
sudo systemctl stop llama-server
./scripts/membw.sh ref                         # reference: the most this memory delivers
sudo systemctl start llama-server
command -v perf || { omarchy snapshot create && sudo pacman -S perf; }
ls /sys/bus/event_source/devices | grep uncore_imc
```

Then, with two tmux panes (prefix, then `v`):

```bash
./scripts/bench.sh write quality-next          # pane 1
./scripts/membw.sh watch 240                   # pane 2, start right after pane 1
```

**Verify:** a reference line (copy and triad GB/s) in `docs/benchmarks.md`; `uncore_imc_0` to `uncore_imc_3` listed; the watch prints read, write and total GB/s. If no `uncore_imc` devices are listed, the kernel does not expose the counters and the comparison falls back to the reference alone.

**How to read it:** bandwidth during writing at 70% or more of the reference means memory is the limit (a smaller quant is the lever). Far below means the CPU is the limit (threads and batching are the levers).

### 11.1 Result (2026-12-20)

| Measure | GB/s |
|---|---|
| Theoretical peak, 4 channels DDR3-1866 | 59.7 |
| Measured maximum (`membw.sh ref`) | 31.0 copy, 35.2 triad |
| Used while quality-next writes | 8 to 9.5 |

**Writing is CPU-limited.** It uses 25 to 30% of the measured bandwidth. Effect on the plan:

| Step | Change |
|---|---|
| 11.2 threads and batches | More important: the CPU is the limit, so how its cores are used is the main lever |
| 11.3 MTP draft length | Unchanged. A CPU limit explains why MTP gains only 15%: checking several tokens at once saves memory reads, not compute |
| 11.6 smaller quant | Lower expectation for writing speed: the CPU does similar work per weight, and 3-bit formats take more work to unpack. Still run, behind the quality gate |
| D17 (128 GB) | Its reason 2 was wrong and has been corrected; the decision stands because 64 GB is enough |

### 11.2 Result (2026-12-20, llama-bench, no MTP)

| Test | Values | Result |
|---|---|---|
| Writing by threads | 6 / 8 / 10 / 12 / 16 | 11.0 / 11.7 / 12.0 / 11.9 / 11.4 tok/s. 10 to 12 best: **keep 12** |
| Reading by micro-batch (`-ub`, batch 2048) | 256 / 512 / 1024 / 2048 | 68 / 92 / 126 / **157 tok/s**. The default is 512: **+71% at 2048** |
| Reading by threads (ub 512) | 8 / 12 / 16 / 24 | 93 to 95 tok/s: no effect |

**Why micro-batches help:** with experts in RAM, the CPU goes through the expert weights once per micro-batch. Bigger micro-batches mean fewer passes for the same prompt. The cost is larger GPU work buffers (more VRAM).

### 11.2b and 11.3 Server confirmation (about 45 minutes)

Test presets (all with 32K context and MTP unless noted): `qn-ub2048`, `qn-ub4096`, `qn-ub2048-d1` (draft length 1), `qn-ub2048-d3` (draft length 3), and `quality-ub2048` (quality with micro-batch 2048).

```bash
omarchy snapshot create
cd ~/trashcan-ai && git pull
sudo systemctl stop llama-server
UBATCH=4096 BATCH=4096 PROMPT=4096 GEN=0 ./scripts/bench.sh quality-next
sudo install -m 0640 -o root -g llama config/llama/models.ini /etc/trashcan/models.ini
sudo systemctl start llama-server
./scripts/bench.sh ttft quality quality-ub2048 quality-next qn-ub2048 qn-ub4096
./scripts/bench.sh write qn-ub2048 qn-ub2048-d1 qn-ub2048-d3
journalctl -u llama-server --since "-60 min" -o cat | grep -iE 'out of memory|failed to allocate|error' | tail -10
git add docs/benchmarks.md && git commit -m "11.2b-11.3: micro-batch and MTP draft length on the server" && git pull && git push
```

**Verify:** a reading-time row per preset and a writing row pair per draft length; no memory errors. Watch both cards' VRAM on the dashboard: neither should pass about 5.8 GB.

**Decide (D19):** adopt the micro-batch size with the shortest long-prompt time that loads without memory errors, for both quality tiers; adopt a draft length only if writing is 10% or more faster than draft 2.

### 11.2b and 11.3 Result (2026-12-20, server)

5,360-token prompt reading time: `quality` 62.6 s to **34.8 s** (micro-batch 2048); `quality-next` 63.3 s to 40.6 s (2048) and **37.9 s** (4096). `llama-bench` at 4096: 179 tok/s on a 4,096-token prompt. MTP draft length: 1 gave +2% (below the 10% bar), 3 was slower. Applied as D19; test presets removed.

### 11.5 Apply (done as D19) and new notes-pipeline baseline

The next step is a notes-pipeline run with D19 in place. Its time is the new baseline for 11.4 (target 588 s or less, was 1,176 s).

**Baseline after D19:** 1,087 s (was 1,176 s). Stages: extract 165 + 181 + 194 s (7,416 tokens), write notes 547 s (7,360 tokens). Time follows tokens written at about 13.5 tok/s, so 11.4 has to cut tokens written, not reading time.

### 11.4 Built (2026-12-20): pipeline v2, options A and B

Agreed with the owner: A (the script builds the tables, the model writes only the narrative) and B (line IDs and short phrases instead of full quotes). C (lower thinking caps) only if the result is still above 588 s.

| Before | After |
|---|---|
| Extract writes a full `[Evidence: Role @ time "5 to 15 words"]` tag per item | Extract writes `L012` and a 4 to 8 word phrase; the script fills in speaker, time and the tag |
| Compose writes all 10 sections, tables included (7,360 tokens) | The model writes 6 narrative sections; the script builds sections 1, 5, 6, 8, 11 and an open-questions table |
| Duplicates merged by the model while rewriting | Exact duplicates dropped by the script; the model lists other duplicates by ID only |
| Speaker check by quote search across the whole transcript | Phrase must be in the cited line (or up to 3 lines away, corrected and counted); speaker always from that line |

Tested without a model: the script steps on a made-up transcript (exact match, wrong line corrected, made-up phrase, too-short phrase, duplicates, a missing narrative section and an ID that does not exist), and the whole pipeline script against a stand-in server.

**Run (twice, same meeting; about 15 minutes each):**

```bash
cd ~/trashcan-ai && git pull
./scripts/notes-pipeline.sh meeting "private/meeting-sync-sanitized.txt" quality-next
./scripts/notes-pipeline.sh meeting "private/meeting-sync-sanitized.txt" quality-next
git add docs/benchmarks.md && git commit -m "11.4: notes pipeline v2, two runs" && git pull && git push
```

**Quality gate:** 95% or more of items verified; 0 wrong speaker and 0 not found in the final check; the owner reads `notes.md` and confirms the topics, decisions and action items match the 14:18 and 19:33 runs.

**11.4 Result:** 911 s and 824 s (was 1,087 s), every item verified, 0 wrong speaker. Narrative 4,224 to 4,633 tokens (was 7,360 for full notes); extract unchanged. Owner checked `notes.md` from the 22:04 run: topics, decisions and action items match the earlier runs. Quality gate passed for v2. Still above 588 s, so C follows.

### 11.4 C: lower thinking caps (2 runs, same meeting)

No code change: the caps are environment variables.

```bash
cd ~/trashcan-ai && git pull
THINK_EXTRACT=800 THINK_COMPOSE=1000 ./scripts/notes-pipeline.sh meeting "private/meeting-sync-sanitized.txt" quality-next
THINK_EXTRACT=800 THINK_COMPOSE=1000 ./scripts/notes-pipeline.sh meeting "private/meeting-sync-sanitized.txt" quality-next
git add docs/benchmarks.md && git commit -m "11.4 C: thinking caps 800/1000, two runs" && git pull && git push
```

Same quality gate. Adopt the lower caps as the new defaults only if the gate holds and the item count stays within the range of the earlier runs (42 to 51).

**11.4 C Result (adopted):** 612 s and 590 s. Both runs were close to 588 s, but neither reached it (1,176 s to about 600 s). 54 of 55 and 49 of 49 items verified, 0 wrong speaker, owner content check passed. Default caps changed to 800 (per part) and 1,000 (narrative) in `scripts/notes-pipeline.sh`.

| Step | Run time | Tokens written | Items verified |
|---|---|---|---|
| Phase 10 pipeline | 1,176 s | 15,070 | 42 of 42 |
| After D19 (micro-batches) | 1,087 s | 14,776 | 49 of 50 |
| v2: line IDs, script-built tables | 824 to 911 s | 11,385 to 12,117 | 100% |
| v2 plus lower thinking caps | **590 to 612 s** | 8,248 to 8,640 | 98 to 100% |

## Phase 11 closed (2026-12-20)

Approximate operational result (strict target still open): checked meeting notes for a 30-minute meeting in about 600 s (was 1,176 s), 98 to 100% of items verified, 0 wrong speaker, owner content check passed. Long-prompt reading on both quality tiers 63 s to 35 to 38 s (D19).

**Deferred:** 11.6, one smaller Qwen4 quant. Writing is CPU-limited (11.1), so a smaller file may not write much faster, and answer quality could drop; it needs a 25 to 30 GB download and a full quality gate. Revisit if writing speed becomes the main wait.

**Not reached:** the 2x raw speed stretch goal. Writing is still about 13 tok/s, limited by the CPU (AVX only).

## Repeatability session (2026-12-21 evening)

Follow-up to the December 21 review (priorities 1 and 4). Prepared and tested off the Mac Pro before the session.

**Finding that changes the reading of the 590 and 612 s runs.** llama-server keeps recent prompts in RAM and reuses them. The dashboard request log for those runs shows each extract call reading about 2,263 of 2,267 prompt tokens from cache: the same meeting had been processed before, so its parts were almost free to read. Only the narrative calls (2,690 and 2,774 tokens, 12 cached) were read fresh. A meeting processed for the first time reads all three parts, about 6,800 tokens at about 140 tok/s, so its run is likely 45 to 50 s longer: roughly 640 to 660 s, not 601 s. Tonight measures that.

**What was added for it:**

- `CACHE_PROMPT=0` in `notes-pipeline.sh`: every request reads its prompt fresh (timing tests). Normal use keeps the cache on.
- `RUN_GROUP=<label>`: labels a set of runs; `bench_record.py stats --group <label> --target 588` prints median, range, stage medians, verification totals and cut-offs.
- Each meeting record now has a run ID, a 10-character fingerprint of the cleaned input (groups runs on the same meeting without naming it), input words, parts, extract and narrative seconds, cut-off count and the cache setting. No names, paths or text.

### Block 1. Install and verify benchmark recording (15 min)

```bash
cd ~/trashcan-ai && git pull
omarchy snapshot create
sudo install -d -o "$USER" -m 0755 /srv/trashcan-bench
python3 -I scripts/bench_record.py sync
sudo install -m 0755 dashboard/sensord.py dashboard/dash.py dashboard/storage.py /opt/trashcan/
sudo systemctl restart trashcan-dash
curl -s localhost:8090/api/bench | jq '.available, (.results | length)'
./scripts/bench.sh ttft quality-next
cmp docs/benchmarks.jsonl /srv/trashcan-bench/benchmarks.jsonl && echo "copies match"
curl -s localhost:8090/api/bench | jq '(.results | length), (.results[-1] | {test, value, build, kernel, settings})'
findmnt -t btrfs
omarchy snapshot --help | grep -i cancel
```

**Verify:** `true` and `122`, then `copies match`, then `123` and a `read 4k prompt` row with build `b13120`, this kernel and the installed `quality-next` preset (`ubatch-size 4096`). Reload the dashboard page without restarting anything: the new row is listed first under "read 4k prompt", once. The last two lines check two statements in the administrator manual (separate subvolumes for `/home` and `/var/log`; the `--cancel` option).

### Block 2. Five runs of the same meeting, prompt cache off (about 55 min)

```bash
./scripts/ask -m quality-next "Reply with the word ready."
for i in 1 2 3 4 5; do CACHE_PROMPT=0 RUN_GROUP=repeat-1221 ./scripts/notes-pipeline.sh meeting private/meeting-sync-sanitized.txt; done
python3 -I scripts/bench_record.py stats --group repeat-1221 --target 588
```

The first line loads the model so no run includes loading time. **Verify:** five runs, the same input fingerprint, 0 cut off, 0 wrong speaker. The strict target counts as reached only if the median is 588 s or less and quality holds.

### Block 3. Two unseen meetings (about 50 min plus review)

Both are about 57 minutes and 8,500 to 9,000 words, three times the reference meeting: 9 parts each, so about 20 to 25 minutes per run. They test generalization, not the 588 s target; compare seconds per part with the reference. Sanitized off the Mac Pro (roles instead of names, generic system names). The HR app meeting repeats about one minute of transcript (a recording artifact), a fair test of duplicate handling. The integration meeting has many figures (record counts, batch sizes, a maintenance date), a fair test of number accuracy.

```bash
RUN_GROUP=unseen-1221 ./scripts/notes-pipeline.sh meeting private/meeting-integration-sanitized.txt
RUN_GROUP=unseen-1221 ./scripts/notes-pipeline.sh meeting private/meeting-hrapp-sanitized.txt
python3 -I scripts/bench_record.py stats --group unseen-1221
```

**Verify:** each run finishes with no cut-off. The owner reads both `notes.md` files against the transcripts: decisions, owners, deadlines, figures, and whether the repeated minute produced duplicate items.

### Block 4. Monitoring overhead (about 15 min, Phase 12.4)

Close every dashboard tab first: the script stands in for one open page itself.

```bash
./scripts/overhead-test.sh quality-next 5
git add docs/benchmarks.md docs/benchmarks.jsonl && git commit -m "2026-12-21 session: recording check, repeat runs, unseen meetings, overhead" && git pull && git push
```

**Verify:** the script ends with "Services restored" and both services active; the result says "under 1%", "over 1%" or "inconclusive" for reading and writing.

### Block 2 result (2026-12-21, 18:15 to 19:08)

Five runs of the reference meeting (input e516e16925, 3,151 words, 3 parts), prompt cache off, model loaded beforehand:

| Run | Seconds | Extract | Narrative | Tokens written | Items verified | To review |
|---|---|---|---|---|---|---|
| 1 | 617 | 400 | 216 | 7,815 | 44 of 44 | 0 |
| 2 | 646 | 412 | 234 | 8,227 | 51 of 51 | 0 |
| 3 | 637 | 416 | 221 | 8,218 | 54 of 55 | 1 |
| 4 | 630 | 397 | 232 | 7,969 | 46 of 46 | 0 |
| 5 | 640 | 418 | 222 | 8,194 | 49 of 51 | 2 |
| **Median** | **637** | **412** | **222** | **8,194** | 244 of 247 (98.8%) | |

- **Strict target not met:** median 637 s, 49 s (8%) above 588 s; range 617 to 646 s (spread 4.5%). Against the 1,176 s baseline that is 1.85 times faster, or 46% less time.
- **Cache explains the earlier 601 s:** the warm-cache runs (590, 612 s) were 25 to 47 s faster than this median, in line with the 45 to 50 s estimated from the cached tokens.
- **Quality held in every run:** 0 wrong speaker, 0 quotes not found, 0 cut off; 1 line ID corrected in two runs; items vary from 44 to 55 between runs of the same meeting.
- **What is left:** about 49 s. Writing runs at about 14 tok/s, so that is about 700 fewer tokens written per meeting, or faster reading (about 65 s of the run is spent reading prompts). Priority 2 (shorter narrative step) is the next lever.

### Block 3 result (2026-12-21, 19:14 to 19:56)

| Meeting (sanitized) | Words | Parts | Seconds | Per 1,000 words | Extract per part | Narrative | Items verified | Final quotes |
|---|---|---|---|---|---|---|---|---|
| Integration failures (cac4447e7b) | 9,053 | 9 | 1,319 | 146 | 117 s | 248 s | 102 of 102 | 98 of 98 OK |
| HR app demo (f547922526) | 8,485 | 9 | 1,164 | 137 | 103 s | 234 s | 72 of 72 | 69 OK, **1 wrong speaker** |
| Reference, block 2 median | 3,151 | 3 | 637 | 202 | 137 s | 222 s | 98.8% | 100% |

- A one-hour meeting takes about 20 minutes. The narrative step barely grows with twice the items (234 to 248 s against 222 s), so cost per word falls for longer meetings.
- No cut-offs in either run.

**The wrong speaker, and the fix.** The model cited the Developer's line for the 4-word phrase "the employee ID number?". Those exact words were on the line before, said by the Project Manager. The first check (C1) accepted a near match (similarity 0.85) in the cited Developer line, so the evidence tag named the wrong speaker; the final check (C2) found the exact words under the Project Manager and flagged it. Reproduced with the same transcript, then fixed in `scripts/notes/meeting_steps.py`: an exact match now always wins. Order: exact in the cited line, exact up to 3 lines away (line corrected), exact anywhere else (needs review), and a near match in the cited line only when the words appear exactly nowhere. The same case now resolves to the Project Manager line; a real speech-to-text difference still passes as a near match. The two checks no longer disagree on this kind of case; C2 stays as the safety net.

**Owner content review (2026-12-21):** both unseen meetings pass (decisions, owners, deadlines and figures checked against the transcripts).

**Rerun with the check fix (2026-12-21 21:50, HR app meeting, same input f547922526):** 1,175 s (first run 1,164 s), 75 of 75 items verified, 68 of 68 final quotes OK, 0 wrong speaker, 0 not found, no line corrections. The model did not cite the earlier phrase this time, so this run confirms no regression; the fix itself is proven by the reproduction on the same transcript.

### Session summary (2026-12-21)

| Question | Answer |
|---|---|
| Benchmark recording and comparison on the Mac Pro | Works: results saved with settings, copies match, kernel shown after a fix |
| First-time meeting, 5 cache-off runs | Median 637 s (617 to 646), 49 s above 588 s; 1.85x faster than 1,176 s |
| Why the earlier 601 s was lower | Prompt cache on repeat runs (25 to 47 s) |
| Accuracy over 8 runs on 3 meetings | 0 wrong speaker after the check fix, 0 not found, 0 cut off; 98.8 to 100% of items verified; owner review: pass |
| Long meetings | About 20 minutes per hour of meeting; 137 to 146 s per 1,000 words |
| Monitoring overhead | Reading under 1%; writing about 8% slower with monitoring on |
| Next | 12.4 option A (10 or 11 threads), then option B (lighter collection), then the narrative step if a gap remains |

### Where things stand (2026-12-22, session closed)

- First-time meeting notes: 637 s median with 12 threads (D21 keeps 12; 11 threads gave 624 s, inside the noise). 1.85x faster than 1,176 s; strict 588 s target missed by 36 to 49 s.
- Accuracy: 0 wrong speaker since the check fix, 98.8 to 100% verified, owner review pass on three meetings.
- Next, when resumed: measure thinking and answer tokens per stage (option 1), then lower caps or a shorter narrative only if the measurement shows room. Option B (lighter monitoring) is housekeeping, not a speed lever.

### Strict 588 s target retired (2026-12-22, owner decision)

The owner removed the strict 588 s target. Final result of Phase 11: checked meeting notes for a 30-minute meeting in a 637 s median on first processing (1,176 s before), 1.85x faster, with accuracy held (0 wrong speaker since the check fix, 98.8 to 100% of items verified, owner review pass on three meetings). Further token savings (thinking caps, shorter narrative) are optional improvements, not a target.

**Promoted (D20, 2026-12-22):** Qwen4 is now the `quality` tier and the `quality-next` name is retired. This document keeps its name and its history under the old names.
