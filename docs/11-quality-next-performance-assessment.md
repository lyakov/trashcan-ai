---
title: "TrashCan AI | quality-next performance assessment"
date: 2026-12-20
model: Qwen4-35B-A3B
status: Proposed Phase 11
repository: https://github.com/lyakov/trashcan-ai
---

# TrashCan AI performance assessment

**Recommendation.** Keep the current 32K `quality-next` preset available as a control. Test CPU threads, prompt batching and draft length first. For meeting notes, move quote retrieval and report formatting into Python. Defer hardware purchases until these tests establish the limits of the current Mac Pro.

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
