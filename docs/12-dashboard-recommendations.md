# TrashCan AI dashboard improvement recommendations

**Phase 12 · December 21, 2026 · In progress**

## December 21 review

**Verify benchmark comparisons on the Mac Pro before adding more views.** Follow the four steps in the [agreed plan](#agreed-plan-2026-12-20). The longer design below is retained as a record of options.

| Step | Evidence in the repository | Next action |
|---|---|---|
| 12.1 Request history and energy | Verified on the Mac Pro. First start stored 28 requests without duplicates. New requests showed 0.4–7.3 Wh. | Keep missing historical energy blank. Separate prompt-heavy requests when comparing Wh per 1,000 generated tokens. |
| 12.2 Benchmark comparison | Recorder and comparison view built. The [data file](benchmarks.jsonl) contains 122 imported rows. Tests documented off the Mac Pro. | Verify a fresh server result and a meeting result on the target machine. |
| 12.3 Bandwidth | Phase 11 successfully measured 8–9.5 GB/s during writing. | Keep the script available on demand. Add live collection only if it answers a recurring question and passes the overhead test. |
| 12.4 Monitoring overhead | No paired on/off result documented. | Measure before expanding telemetry. |

### Highest priority checks

1. **Verify the recording path.** Follow [section 8.8](08-operations.md) to prepare the shared directory. Record a fresh benchmark, confirm that the repository and shared JSONL copies agree, and verify that the dashboard refreshes without restart. Check the installed preset, build, units, counts and settings against the source. Confirm that a repeated page refresh adds no duplicate rows.
2. **Correct imported metadata.** The [recorder](../scripts/bench_record.py) falls back to the pinned build and the importing host’s kernel when historical headings omit them. For example, the 22:35 meeting row lists kernel `6.18.44-fc-v3140` although the [original heading](benchmarks.md) specifies none. Store unknown fields as null, label them unknown and repair only affected imported fields. Preserve measured values and any later native records.
3. **Guard comparisons.** The [comparison table](../dashboard/dash.py) filters by test and optionally tier, then defaults to the oldest matching tier row. Require an explicit baseline for historical rows with missing settings. Show a warning for mismatched prompt lengths, cache state, output limits, build or workload. Suppress speed ratios for incompatible units, failed runs or zero denominators. Display both speedup and time saved, since 1.67× speed means about 40% less time.
4. **Keep stage and quality evidence together.** Add a non-sensitive run ID, extraction and narrative seconds, review count, truncation status and verification counts to future meeting records. The [Phase 11 review](11-quality-next-performance-assessment.md) reports a 601-second median against a 588-second target. Show both individual runs and sample size. Avoid storing names, source text, file paths or prompts.

### Proposed overhead test

Compare identical warmed requests with monitoring fully off and fully on, including the sensor helper and one open dashboard in the on condition. Keep llama-server running. Alternate order across at least five pairs and collect timings from the benchmark client in both conditions. Keep prompt reuse, preset, output length and thermal conditions comparable. Restore the original service state afterward.

Report paired percentage changes separately for reading and writing, plus the range. Aim for less than 1% slowdown in each phase. If noise masks a 1% effect, increase repetitions or mark the result inconclusive. If slowdown is repeatable, isolate the sensor helper, database writes and browser polling before adding counters.

**Keep deferred** the six-view redesign, alert engine, long-term chart storage and frontend split. The current single-user design can answer the immediate performance questions with smaller changes.

## Original proposal · December 20

Start with persistent request history, side-by-side benchmark comparisons and rules for identifying likely bottlenecks. These three features will help determine which changes improve `quality-next` on the 2013 Mac Pro. The proposed dashboard should measure its own overhead as well.

## Current dashboard

The [web dashboard](https://github.com/lyakov/trashcan-ai/blob/main/dashboard/dash.py) already shows power, CPU, dual GPU activity, cooling, memory, model residency, services and live inference. It tracks reading progress, writing speed, context use and multi-token prediction (MTP) acceptance. The last 20 completed requests include cache reuse, throughput, server time and truncation indicators.

The [sensor helper](https://github.com/lyakov/trashcan-ai/blob/main/dashboard/sensord.py) collects live hardware readings every two seconds. Completed request records can arrive up to 20 seconds later. The dashboard retains 24 hours of history. Show a separate freshness timestamp for each source so a delayed log entry does not look like a service failure.

## Navigation and overview

| View | Main question | What to show |
|---|---|---|
| Overview | What is happening now? | Active model, request phase, progress, speeds, context, hardware and warnings |
| Inference | Where did the request spend its time? | Phase timings, cache reuse, MTP and finish reason |
| Hardware | Which resource needs investigation? | Per-core activity, clocks, both GPUs, memory, storage, power and temperatures |
| Benchmarks | Which configuration performed better? | Matched runs, configuration differences and target progress |
| Workloads | Which step delayed the report? | Pipeline stage, elapsed time, tokens and evidence checks |
| History | When did performance change? | Searchable requests, configuration changes, service events and alerts |

Place the active request above the hardware cards. Distinguish live speed from the last completed request. When idle, show the last completion time. On a narrow screen, keep model, phase, progress and warnings visible first.

**Illustrative active request.** With 1,280 tokens generated against a 4,096-token limit at 13.1 tokens/s, reaching the limit would take about another 215 seconds at the same rate. Label this “Time to token limit at current speed.” The model may finish earlier or slow down. Omit the estimate when the limit or speed is unknown.

## Ten recommended improvements

### 1. Track performance targets

Use separate baselines for each model, workload, prompt length and cache state. The figures below come from the [December 20 benchmarks](https://github.com/lyakov/trashcan-ai/blob/main/docs/benchmarks.md). Targets are proposed goals.

| Metric | Recorded baseline | 2× speed target |
|---|---:|---:|
| Fresh reading, 5,373 tokens | 85 tokens/s | 170 tokens/s |
| Short-prompt writing, 32K preset | 13.1 tokens/s | 26.2 tokens/s |
| Long-prompt writing, 32K preset | 11.6 tokens/s | 23.2 tokens/s |
| Checked notes for a 30-minute meeting | 19 min 36 s | 9 min 48 s |

Show the rolling median, sample size, best result, change from baseline and remaining gap. For throughput, divide current speed by baseline speed. For elapsed time, divide baseline time by current time. A 2× speedup means a 50% reduction in elapsed time for the same work.

### 2. Identify possible bottlenecks

Use local rules. Show observations, a possible explanation, confidence and a suggested test. Avoid running another model during measurement.

| Observation | Possible cause | Next test |
|---|---|---|
| Busy CPU, lightly loaded GPUs | CPU expert calculations | Compare thread counts with the same prompt |
| Busy GPUs, lightly loaded CPU | GPU compute limit | Compare processing phase and GPU clocks |
| Bandwidth near measured capacity | Memory traffic | Compare expert quantizations |
| Sustained difference between GPUs | Uneven work distribution | Inspect layer placement and VRAM use |
| Rising temperature and falling speed | Thermal throttling | Check clock changes under sustained load |
| Disk reads during generation | Paging or model file access | Check major page faults and cache residency |
| Low MTP acceptance | Draft verification overhead | Compare matched runs with MTP disabled |
| Slower generation at longer contexts | Context processing cost | Repeat at fixed context lengths |

### 3. Compare benchmark runs

| Configuration | Long read, tokens/s | Short write, tokens/s | Short MTP acceptance | Short write change |
|---|---:|---:|---:|---:|
| 32K baseline | 85 | 13.1 | 56% | Baseline |
| 2 GB dynamic GPU cache | 84 | 7.9 | 55% | −39.7% |
| 4 GB dynamic GPU cache | 85 | 10.5 | 53% | −19.8% |
| Single GPU | 88 | 13.6 | 62% | +3.8% |

Reading and writing come from separate tests at 16:05 and 15:51. Preserve both run IDs. The small single-GPU difference merits repeat testing before changing defaults.

Allow filtering by model, quantization, thread counts, batch sizes, context, GPU placement, MTP settings, llama.cpp build, prompt length and date. Highlight changed settings between selected runs. Flag different workloads, cache states or output lengths before ranking results.

### 4. Break down request time

Expand each request row to show queue time, model loading, prompt processing, first-token latency, generation, total elapsed time, cached tokens and finish reason. Keep client and server timings separate. First-token latency overlaps other phases and must not be added to their total.

Use completed logs for final counts and live slot data for progress. Add client timing for streaming first-token measurements where needed. Mark missing data as unavailable. Monitor only the loaded model.

### 5. Measure memory bandwidth

Check which memory-controller counters the Xeon and Linux installation expose. If supported, chart reads, writes and combined GB/s against measured sustainable bandwidth. Add major page faults, swap activity and SSD throughput. If counters are unavailable, show a separate reference benchmark. RAM occupancy alone cannot establish saturation.

### 6. Measure MTP effectiveness

Show draft length, drafted, accepted and rejected counts, acceptance percentage and speed change against comparable runs without MTP. For example, 370 accepted out of 657 drafted leaves 287 rejected and gives 56.3% acceptance. Earlier tests recorded 11.3 versus 13.0 tokens/s, about a 15% gain. Keep the earlier comparison separate from live acceptance data.

Chart acceptance alongside generation speed and total request time. Select settings by workload completion time and answer quality.

### 7. Monitor meeting notes and document processing

Show cleaning, splitting, extraction for each part, evidence verification, report generation and final validation. For each stage, record start time, duration, tokens processed, tokens generated, status and failure category.

The reference meeting took 1,176 seconds and generated 15,070 tokens. All 42 extracted items passed the evidence check. All 72 final quotes matched, with zero wrong speakers. Preserve checks for unsupported claims, incorrect numbers and unnamed owners. A matching quote cannot establish that the summary interpreted it correctly.

Use opaque job IDs. Exclude transcripts, filenames, names, prompts and generated text from storage, logs and exports.

### 8. Estimate energy and operating costs

Integrate sampled system watts over elapsed seconds and divide by 3,600 to obtain watt-hours. Track energy per request, Wh per 1,000 generated tokens, tokens per Wh, daily consumption and estimated monthly cost. Separate idle and active power. Label the SMC reading as an estimate and flag missing samples.

For illustration, 215 W sustained for 1,176 seconds uses about 70.2 Wh. At a configurable $0.30/kWh, that costs about $0.021 per meeting or $2.11 per 100 meetings.

### 9. Persist history and support exports

Use SQLite outside the Git repository. Batch writes and run retention cleanup away from benchmark runs. Keep the most recent requests visible while allowing older records to be searched.

| Record | Resolution | Proposed retention |
|---|---|---|
| Live telemetry | 2 seconds | 24 hours |
| Historical trends | 1 minute | 30 days |
| Long-term trends | 1 hour | 1 year |
| Request statistics | Per request | 90 days |
| Benchmark results | Per run | Indefinite |
| Configuration changes | Per change | Indefinite |

Export filtered results as CSV for Excel or Tableau, JSON for analysis and Markdown for reports. Include units, time zone, date range and configuration ID. Store only approved numeric and categorical fields. Exclude secrets and raw server responses.

### 10. Flag regressions and failures

These are starting thresholds for calibration. Require enough comparable samples before issuing performance warnings. Suppress duplicates and show recovery time.

| Signal | Initial rule |
|---|---|
| Reading slowdown | 20% below matched baseline |
| Writing slowdown | 15% below matched baseline |
| MTP acceptance | Below 35% across a sufficient sample |
| Context use | Warning at 80%, critical at 95% |
| Truncation or service failure | Flag on detection |
| Unexpected model reload | Record event |
| Live hardware sensors stale | Older than 10 seconds |
| Swap activity | Sustained during inference |
| GPU imbalance | Difference above 30 percentage points for 60 seconds |

## Charts and visual design

Keep power, temperature, writing speed and load charts. Add reading speed, generation versus context length, CPU versus generation speed, GPU balance, MTP acceptance versus speed, prompt reuse, energy efficiency, request duration distribution, model comparisons and benchmark trends.

Offer 15-minute, 1-hour, 6-hour, 24-hour, 7-day and 30-day ranges. Use matching time axes, visible units and gaps for missing readings. Provide sortable tables, expandable details, tooltips, full-screen mode, pause and resume controls, and a last-update timestamp.

| Element | Proposed colors |
|---|---|
| Background, cards, borders | `#0B1120`, `#111C2E`, `#243247` |
| Primary and secondary text | `#F1F5F9`, `#94A3B8` |
| Reading, writing, MTP | `#38BDF8`, `#2DD4BF`, `#A78BFA` |
| Healthy, warning, critical | `#4ADE80`, `#FBBF24`, `#F87171` |

Pair colors with labels and symbols so every status remains readable without color.

## Proposed architecture

```mermaid
flowchart TD
    A[Sensor helper] --> B[Telemetry collector]
    C[Loaded model] --> B
    B --> D[SQLite]
    E[Benchmark results] --> D
    F[Pipeline statistics] --> D
    D --> G[Analysis and alerts]
    G --> H[Read-only API]
    H --> I[Web dashboard]
    H --> J[Terminal view]
    H --> K[Exports]
```

Keep the privileged sensor helper isolated from the network and run the web service without root privileges. Maintain local operation without cloud services or external script dependencies. Preserve the existing API and terminal view during migration.

| Proposed location under dashboard/ | Responsibility |
|---|---|
| dash.py and sensord.py | Existing API, live collection and hardware sensors |
| storage.py | SQLite schema, retention and aggregation |
| analysis.py and alerts.py | Matched comparisons, diagnostic rules and alerts |
| benchmarks.py and workloads.py | Import run and stage statistics |
| export.py | Filtered CSV, JSON and Markdown |
| static/index.html and static/dashboard.css | Layout and responsive styling |
| static/dashboard.js and static/charts.js | Interaction, refresh and charts |

## Proposed implementation sequence

| Phase | Deliverable | Priority |
|---|---|---|
| 12.1 | Separate frontend assets from the Python server | High |
| 12.2 | Persistent request and telemetry history | Critical |
| 12.3 | Overview and active request panel | High |
| 12.4 | Inference and MTP analysis | Critical |
| 12.5 | Benchmark comparison and target tracking | Critical |
| 12.6 | Hardware diagnostics | High |
| 12.7 | Pipeline stage monitoring | High |
| 12.8 | Alerts and regression detection | High |
| 12.9 | Energy and cost estimates | Medium |
| 12.10 | Exports, validation and documentation | High |

### Acceptance tests

1. Restart the dashboard and verify that retained history survives without duplicate request records.
2. Replay the reference benchmark rows and verify the percentage changes, units and workload labels.
3. Simulate stale sensors, a delayed completion log and an interrupted request. Confirm that each appears distinctly.
4. Check that an idle dashboard never loads a model. Inspect database rows and exports for sensitive content.
5. Alternate identical warmed runs with monitoring enabled and disabled. Compare median reading and writing speeds. Aim for less than 1% overhead. If natural variation obscures that difference, report the result as inconclusive.
6. Confirm that the terminal view still works and that key metrics remain visible on desktop and mobile.

## Project references

- [Operations runbook, section 8.8](https://github.com/lyakov/trashcan-ai/blob/main/docs/08-operations.md)
- [Model presets](https://github.com/lyakov/trashcan-ai/blob/main/config/llama/models.ini)
- [Architectural decisions](https://github.com/lyakov/trashcan-ai/blob/main/docs/decisions.md)
- [Notes pipeline](https://github.com/lyakov/trashcan-ai/blob/main/scripts/notes-pipeline.sh)
- [Evidence verification](https://github.com/lyakov/trashcan-ai/blob/main/docs/10-notes-pipeline.md)

## Agreed plan (2026-12-20)

The proposal above is kept as written. For a single-user machine about a third of it is worth building now; the rest is deferred until a question needs it.

| Recommendation | Position | Reason |
|---|---|---|
| Persistent request history | Agreed, minimal | One SQLite table of request rows, 90 days, outside git; searchable with `sqlite3` |
| Benchmark comparison | Agreed, simplified | `bench.sh` also saves each result as one line of data; a page section compares two configurations |
| Memory bandwidth | Agreed, script first | `scripts/membw.sh` (Phase 11.1). Added to the dashboard only if the counters work |
| Energy per request | Agreed | Wh per request from the power samples already collected |
| Freshness per source, time to token limit | Agreed | Small and clear |
| Overhead test | Agreed | Dashboard on vs off, alternating runs |
| Pipeline stage monitoring | Agreed as data, not a view | Stage timings are in the pipeline output (Phase 11.1) |
| Six views, bottleneck rules, alerts engine | Deferred | Large build for one user; revisit if a check is repeated by hand often |
| Split page into static files | Not done | The single file is deliberate (one file to install); revisit only with several views |
| 30-day and 1-year chart retention | Deferred | No current question needs it |
| CSV, JSON, Markdown exports | Deferred | SQLite plus `sqlite3 -csv` covers it |
| New color palette | Not done | Visual change without new information |

| Step | What |
|---|---|
| 12.1 | Request history in SQLite (90 days), energy per request, freshness per source, time to token limit |
| 12.2 | Benchmark results saved as data; side-by-side comparison section |
| 12.3 | Memory bandwidth on the dashboard, only if Phase 11.1 shows the counters work |
| 12.4 | Overhead test (dashboard on vs off) |

Privacy rules stay: no prompt or answer text is stored; the web part stays unprivileged; the root helper keeps no network.

### 12.1 Built (2026-12-20)

- `dashboard/storage.py`: SQLite table `requests` in `/var/lib/trashcan-dash/history.sqlite`, one row per finished request, unique on (model, task, end) so repeats and restarts never add duplicates; rows older than 90 days removed hourly. Columns are numbers and labels only (model, tokens, speeds, seconds, context, result, Wh, average W).
- Energy per request: the dashboard keeps 3 hours of 2 s power samples in memory and integrates them over the request's server time. Empty when samples cover less than 80% of the request, so a gap never shows as a low number. Counts the whole machine, idle share included.
- Page: Energy column in Recent requests, "Last 7 days by model" table (requests, tokens, median write speed, Wh, Wh per 1,000 tokens, cut-offs), data age per source in the Services card (sensors over 10 s, request log over 90 s, model server over 10 s shown in amber), "Time to limit at current speed" while writing. `trashcan-top` shows Wh per request.
- API: `/api/requests?days=7&model=X`, `/api/summary?days=7`.
- Tested without the Mac Pro: energy sums, gap handling, duplicates across repeated reads and a restart, 90-day cleanup, time-to-limit arithmetic, and the demo page.
- Not built: labelling benchmark requests as tests (the dashboard has no reliable way to tell them apart; deferred).

Install: the update steps in docs/08-operations.md 8.8 (now include `storage.py`).

**Verified on the Mac Pro (2026-12-21):** 28 requests stored from the server log on first start (no duplicates); requests from before the install show no energy, as designed; new requests show 0.4 to 7.3 Wh each; data age sensors 2 s, request log 5 s, model server 0 s; idle 70 W. Note for reading the summary: Wh per 1,000 tokens written includes the energy spent reading the prompt, so prompt-heavy requests (for example 11,000 tokens read, 395 written) raise it.

### 12.2 Built (2026-12-21)

- `scripts/bench_record.py` saves each result as one JSON line in `docs/benchmarks.jsonl`: llama-bench rows (with the settings that varied per row), server reading and writing tests (with the installed preset at that time and MTP counts), and notes-pipeline meeting runs (seconds, tokens, items verified, wrong speaker, thinking caps). Called by `bench.sh` and `notes-pipeline.sh`.
- 122 earlier results imported from `docs/benchmarks.md` (llama-bench, time to first token, writing speed, meeting pipeline runs); their settings were not recorded as data, so they compare by value only.
- Dashboard: "Benchmark comparison" section: pick a test and model, pick a base row; each row shows speed against the base (1.71x means 71% faster; for seconds, base time divided by this time) and which settings changed. Reads `/srv/trashcan-bench/benchmarks.jsonl` (the dashboard cannot read home folders), only when the file changes.
- Recent requests: read speed shows "-" when fewer than 100 prompt tokens were read (the rest came from cache), because a speed over a handful of tokens means nothing.
- Tested without the Mac Pro: recording from a llama-bench table, server responses (reading, writing with MTP, a broken response) and a pipeline run; the import; the comparison page with the imported data.

### 12.2 safeguards and 12.4 tool (2026-12-21)

From the December 21 review, built and tested off the Mac Pro:

- **Imported metadata:** a result imported from `benchmarks.md` keeps build and kernel only when its heading states them; otherwise they are empty (shown as unknown), never filled in from the computer doing the import. The 122 rows were imported again (no native records existed yet). The 9 meeting rows now have no build or kernel.
- **Comparison guards:** the default base is the oldest usable row of the newest model that has recorded settings; when no row has settings, the page asks you to pick one. Each row lists in amber what differs from the base besides settings (llama.cpp build, kernel, prompt length or input length over 10%, a different meeting, prompt cache). Failed or cut-off runs, and units that are not speeds, get no ratio. Speed shows as "1.67x · 40% less time", with seconds saved for timed runs.
- **Meeting records:** run ID, input fingerprint, words, parts, extract and narrative seconds, cut-offs, cache setting, group label (see the Phase 11 repeatability session).
- **12.4:** `scripts/overhead-test.sh [tier] [pairs]` runs the paired off/on test described above (alternating order, stand-in for one open page, services restored on exit, verdict under 1%, over 1% or inconclusive against the run-to-run spread). Results go to `benchmarks.md` and `.jsonl`. Tested with stand-in services and a stand-in server.

Tonight's commands are in the Phase 11 doc, "Repeatability session".

### 12.4 Result (2026-12-21 21:31): reading under 1%, writing about 8% slower with monitoring on

`./scripts/overhead-test.sh quality-next 5`, alternating order:

| Pair | Order | Read off / on (tok/s) | Read slowdown | Write off / on (tok/s) | Write slowdown |
|---|---|---|---|---|---|
| 1 | off-on | 143.2 / 143.2 | 0.0% | 14.30 / 12.56 | +12.2% |
| 2 | on-off | 144.0 / 142.6 | +1.0% | 13.82 / 12.46 | +9.8% |
| 3 | off-on | 143.2 / 142.5 | +0.5% | 13.32 / 13.41 | -0.7% |
| 4 | on-off | 143.0 / 142.8 | +0.2% | 13.78 / 13.36 | +3.0% |
| 5 | off-on | 144.2 / 143.2 | +0.7% | 13.76 / 12.64 | +8.1% |

- **Reading: under 1%** (median +0.5%).
- **Writing: over 1%** (median +8.1%, range -0.7% to +12.2%). Writing is noisy (off runs spread 7.1%), but 4 of 5 pairs are slower with monitoring on and the "on" values cluster at about 12.5 tok/s, against about 13.8 with it off. The target is not met for writing.

**Likely cause (not yet proven).** Writing is CPU-limited (11.1) and runs 12 threads on the 12 cores; every step waits for the slowest thread, so a short burst of other work on any core delays all of them. Reading is mostly GPU work in large batches and barely notices. The sensor helper does three things that cost CPU: every 20 s it reads 24 hours of `llama-server` journal as JSON and parses it, and runs `fincore` over the model files; every 2 s it starts `radeontop` once per GPU (about 1 s each). The uneven pairs fit a 20 s burst that a 23 s writing test sometimes catches twice and sometimes not at all.

**Why it matters:** the five block 2 runs had monitoring on. About 570 of their 637 s is writing; 8% of that is about 45 s, close to the 49 s gap to 588 s. If the cause is confirmed and removed, the strict target may be in reach without touching the model. That is a hypothesis until measured.

**Next (proposed, not done):** measure each service's CPU time; then test (a) 10 or 11 model threads (11.2 showed 10 to 12 threads write at the same speed, so this leaves a core free at no cost), and (b) lighter collection: read the journal from the last position instead of 24 hours every 20 s, `fincore` every few minutes, and pause the slow readings while a model is writing.

**CPU time of the monitoring services (2026-12-21, idle, 60 s):** `trashcan-sensord` 1.75 CPU-seconds per minute, `trashcan-dash` 0.30. On average that is small (about 3% of one core), so the writing slowdown, if caused by monitoring, comes from short bursts landing on a core the model is waiting for, not from steady load. Owner decision: option C (fewer threads first, then lighter collection), next session.

### 12.4 option A: fewer model threads (prepared 2026-12-21, run next session, about 1 hour)

Test presets `qn-t10` and `qn-t11` (quality-next with 10 or 11 threads) are in `config/llama/models.ini`.

```bash
cd ~/trashcan-ai && git pull
omarchy snapshot create
sudo install -m 0640 -o root -g llama config/llama/models.ini /etc/trashcan/models.ini
sudo systemctl restart llama-server
./scripts/bench.sh ttft quality-next qn-t11 qn-t10
./scripts/bench.sh write quality-next qn-t11 qn-t10
./scripts/overhead-test.sh qn-t11 5
./scripts/overhead-test.sh qn-t10 5
git add docs/benchmarks.md docs/benchmarks.jsonl && git commit -m "12.4 option A: threads 10/11 with monitoring" && git pull && git push
```

**Decide:** adopt the thread count whose writing speed with monitoring on is highest, provided reading is within 3% of 12 threads and the overhead test says under 1% or inconclusive for writing. Then three cache-off pipeline runs with that preset (`CACHE_PROMPT=0 RUN_GROUP=threads-<n>`) against the block 2 median of 637 s. Record as D21.

### 12.4 option A result (2026-12-22)

Reading with 10, 11 or 12 threads: 141 to 142 tok/s, no difference. Monitoring overhead, 5 pairs each (12 threads from 2026-12-21):

| Threads | Read slowdown (median) | Write off (median tok/s) | Write on (median tok/s) | Write slowdown (median, range) | Verdict for writing |
|---|---|---|---|---|---|
| 12 | +0.5% | 13.78 | 12.64 | +8.1% (-0.7 to +12.2) | over 1% |
| 11 | +0.3% | 13.02 | 13.50 | -0.9% (-3.8 to +3.9) | inconclusive (no slowdown seen) |
| 10 | 0.0% | 12.84 | 13.19 | -2.3% (-9.9 to +0.7) | inconclusive (no slowdown seen) |

- With 10 or 11 threads the writing penalty from monitoring is gone: the medians are slightly negative, inside the noise. This supports the core-contention explanation: with 12 threads on 12 cores, monitoring bursts hold up the model's slowest thread.
- With monitoring on, which is normal use, 11 threads wrote fastest (median 13.50 tok/s against 12.64 for 12 threads). The days and runs differ and single-run noise is 5 to 12%, so the size of the gain is not proven.
- Single 700-token write tests earlier the same evening (monitoring on) showed no clear difference (12 threads 12.5 / 12.4, 11 threads 12.8 / 12.3, 10 threads 12.9 / 11.8), which is why the decision rests on the meeting pipeline below.
- The first attempt at these tests stopped at the sudo password prompt, unattended; nothing had changed. Run `sudo -v` right before the tests.

**Candidate:** 11 threads (reading unchanged, highest writing with monitoring on, no measurable monitoring penalty). **Deciding test:** three cache-off meeting runs with `qn-t11` against the 637 s median (12 threads, 2026-12-21).

**Deciding test (2026-12-22):** three cache-off meeting runs with `qn-t11`: median 624 s (623 to 641) against 637 s with 12 threads. No proven gain (rule: under about 615 s). Recorded as D21: keep 12 threads; test presets removed. Monitoring costs little in the meeting workload, so option B (lighter collection) has low expected value for speed; it stays a good-housekeeping item.
