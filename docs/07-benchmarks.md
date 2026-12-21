# Phase 7: Benchmarks

**Goal:** A recorded baseline for each tier, so you can tell later whether an update made things better or worse, and so you know realistic response times for RAG and agents.
**Time:** About 1 hour.

---

## 7.1 What gets measured and why

| Measure | Tool | Why it matters |
|---|---|---|
| Prompt processing (pp512), tok/s | `llama-bench` | How fast the model reads input. Drives RAG and agent wait times |
| Generation (tg128), tok/s | `llama-bench` | How fast answers appear |
| Time to first token for a ~4,000-token prompt | `scripts/bench.sh ttft` | What a typical RAG question or agent turn actually feels like |
| Temperatures and fan under GPU load | `sensors` | Confirms cooling holds with both GPUs busy |
| Power at the wall (optional) | Plug-in power meter | Running cost. Expect roughly 250 to 300 W under full load |

`llama-bench` numbers are for comparing settings and versions with each other. Real use through the server is usually a bit slower.

---

## 7.2 Run

The benchmark needs the GPUs to itself, so stop the server first:

```bash
sudo systemctl stop llama-server
cd ~/trashcan-ai
./scripts/bench.sh all      # llama-bench on fast, code, quality; about 20 to 30 minutes
sudo systemctl start llama-server
./scripts/bench.sh ttft     # time to first token through the running server
```

In a second terminal, keep `watch -n 2 sensors` open during the run.

Results are appended to `docs/benchmarks.md` with the date and the pinned llama.cpp version, and saved as data in `docs/benchmarks.jsonl` for the dashboard's comparison (Phase 12.2). Commit both.

---

## 7.3 Tuning experiments (optional)

Change one thing at a time and re-run the matching tier:

| Experiment | How | What to expect |
|---|---|---|
| Flash attention | `FA=1 ./scripts/bench.sh code` | Gribben found it slow or unstable on this GPU; keep it off unless it wins |
| Fewer experts on CPU for `quality` | `NCMOE=36 ./scripts/bench.sh quality` (lower numbers put more on the GPUs) | May help until a card runs out of VRAM |
| Threads for `quality` | `THREADS=10 ./scripts/bench.sh quality` | 12 (physical cores) is usually best; 24 (with hyper-threads) is usually worse |

If an experiment wins, update `config/llama/models.ini`, reinstall it (`sudo install -m 0640 -o root -g llama config/llama/models.ini /etc/trashcan/models.ini`), restart `llama-server`, and record the decision in `docs/decisions.md`.

---

## Exit criteria

- [ ] `docs/benchmarks.md` has pp512 and tg128 for all three tiers and a TTFT figure
- [ ] Temperatures stayed in range during GPU load
- [ ] Results committed

Next: [Phase 8: Operations](08-operations.md)
