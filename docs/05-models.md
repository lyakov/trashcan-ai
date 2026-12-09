# Phase 5: Models

**Goal:** Download one model per tier, give each a stable name, and prove each one loads and answers on the intended hardware.
**Time:** 1 to 2 hours, mostly download (about 31 GB total).

**Checked 2026-12-09:** each repo below has exactly one file matching the script's pattern: `Qwen3.5-4B-Q4_K_M.gguf` (2.7 GB), `Qwen3.5-9B-Q4_K_M.gguf` (5.7 GB), `Qwen3.6-35B-A3B-UD-Q4_K_M.gguf` (22.1 GB, one file, not split; Unsloth's "UD" variant), `nomic-embed-text-v1.5.Q8_0.gguf` (0.15 GB). Vision projector files (`mmproj-*`) are skipped.

---

## 5.1 The tier design

| Tier (API name) | Model | Size (approx.) | Runs on | Expected speed | Use it for |
|---|---|---|---|---|---|
| `fast` | Qwen3.5-4B, Q4_K_M | 2.7 GB | Both GPUs | Fastest | Quick questions, titles and summaries inside Open WebUI, light agent steps |
| `code` | Qwen3.5-9B, Q4_K_M | 5.7 GB | Both GPUs | About 19 tok/s (Gribben, D700) | Coding help, agent loops, everyday chat |
| `quality` | Qwen3.6-35B-A3B, UD-Q4_K_M | 22.1 GB | GPUs for attention, system RAM for experts | About 7 tok/s (Gribben, D700) | Best answers, RAG answers, harder reasoning |
| `embed` (separate server) | nomic-embed-text-v1.5, Q8_0 | 0.15 GB | CPU | N/A | Turning documents into vectors for RAG |

**Why these sizes:** Each D700 has 6 GB, and splitting a model by layers across both cards does not make one 12 GB pool; each card still holds its own share plus working memory. Models up to about 9B at Q4 fit fully on the GPUs. Anything bigger is slow if only partly on the GPUs, because of the old PCIe link, with one exception: mixture-of-experts (MoE) models. Qwen3.6-35B-A3B has 35B parameters but only uses about 3B for each token, so keeping the shared parts on the GPUs and the experts in your 64 GB of RAM works reasonably well.

**Why embeddings get their own server:** The main server keeps one model loaded at a time. If embeddings lived there, every RAG question would unload the chat model to embed the question, then reload it. A tiny CPU-only embedding server on port 8081 avoids that swap.

**Stable names:** The download script saves each model under `/srv/llm/models/<repo>/` and creates a link such as `/srv/llm/models/code.gguf`. The server config points at the links, so changing a model later means re-pointing a link, not editing configs.

---

## 5.2 Download

```bash
sudo pacman -S --needed uv     # provides uvx, used to run the Hugging Face CLI without installing it globally
df -h /srv                     # confirm at least 40 GB free

cd ~/trashcan-ai
./scripts/download-models.sh embed
./scripts/download-models.sh fast
./scripts/download-models.sh code
./scripts/download-models.sh quality     # the big one, ~22 GB

ls -l /srv/llm/models/*.gguf
```

**If a download fails with "no matching files":** model repos sometimes rename files. Open the repo page shown in the error on huggingface.co, find the Q4_K_M (or Q8_0 for embed) file name, and adjust the pattern in `scripts/download-models.sh`. Commit the change.

---

## 5.3 Smoke test each tier by hand

**Why by hand first:** If something fails here you see the full error directly, instead of digging through service logs.

Run each command, wait for `server is listening`, then in a second terminal send a test request. Stop the server with Ctrl+C before the next tier.

**Tier: code (fully on both GPUs)**

```bash
/opt/llama.cpp/bin/llama-server -m /srv/llm/models/code.gguf \
  -ngl 99 -sm layer -t 2 -c 8192 --port 8099
```

**Tier: fast** - same command with `fast.gguf`.

**Tier: quality (attention on GPUs, experts on CPU)**

```bash
/opt/llama.cpp/bin/llama-server -m /srv/llm/models/quality.gguf \
  -ngl 99 --n-cpu-moe 99 -sm layer -t 12 -c 16384 --port 8099
```

**Test request (second terminal):**

```bash
curl -s http://127.0.0.1:8099/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"messages":[{"role":"user","content":"In two sentences, what is a Mac Pro 6,1?"}]}' \
  | jq -r '.choices[0].message.content, .timings'
```

The `timings` block shows `prompt_per_second` (reading speed) and `predicted_per_second` (generation speed). Note both; Phase 7 measures them properly.

**What the flags mean:**

| Flag | Meaning |
|---|---|
| `-ngl 99` | Put all layers on the GPUs |
| `-sm layer` | Split the layers across both GPUs |
| `--n-cpu-moe 99` | Keep the expert weights of all layers in system RAM |
| `-t 2` / `-t 12` | CPU threads. GPU-only tiers need few (extra threads just wait); the quality tier needs all 12 physical cores |
| `-c` | Context size in tokens. Larger uses more memory |

**Watch the GPUs while a request runs** (in a third terminal): `watch -n 1 'cat /sys/class/drm/card*/device/gpu_busy_percent /sys/class/drm/card*/device/mem_info_vram_used'`.

---

## 5.4 Install the router presets

The production server runs in "router" mode: one process that loads whichever tier a request names (`"model": "code"`) and unloads the previous one. The presets live in `config/llama/models.ini`.

```bash
sudo install -m 0640 -o root -g llama config/llama/models.ini /etc/trashcan/models.ini
```

**If a tier ran out of memory in 5.3** (errors mentioning allocation or `ErrorOutOfDeviceMemory`): lower its `ctx-size` in `models.ini`, reinstall the file, and note the change in `docs/decisions.md`.

---

## Exit criteria

- [ ] Four model links exist in `/srv/llm/models/` (`fast`, `code`, `quality`, `embed`)
- [ ] `fast`, `code` and `quality` each answered the test request
- [ ] Generation speed for `code` and `quality` noted
- [ ] `/etc/trashcan/models.ini` installed

Next: [Phase 6: Serving and clients](06-serving-and-clients.md)
