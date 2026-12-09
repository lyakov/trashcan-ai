# Phase 5: Models

**Goal:** Download one model per tier, give each a stable name, and prove each one loads and answers on the intended hardware.
**Time:** 1 to 2 hours, mostly download (about 31 GB total).

**Checked 2026-12-09:** each repo below has exactly one file matching the script's pattern: `Qwen3.5-4B-Q4_K_M.gguf` (2.7 GB), `Qwen3.5-9B-Q4_K_M.gguf` (5.7 GB), `Qwen3.6-35B-A3B-UD-Q4_K_M.gguf` (22.1 GB, one file, not split; Unsloth's "UD" variant), `nomic-embed-text-v1.5.Q8_0.gguf` (0.15 GB). Vision projector files (`mmproj-*`) are skipped.

---

## 5.1 The tier design

| Tier (API name) | Model | Size (approx.) | Runs on | Expected speed | Use it for |
|---|---|---|---|---|---|
| `fast` | Qwen3.5-4B, Q4_K_M | 2.7 GB | Both GPUs | 25.7 tok/s measured, thinking off | Titles, summaries and rewording text you give it. Not for facts |
| `code` | Qwen3.5-9B, Q4_K_M | 5.7 GB | Both GPUs | 18.6 tok/s measured, thinking off | Coding help, agent loops. `code-think` = same model with thinking on |
| `quality` | Qwen3.6-35B-A3B, UD-Q4_K_M | 22.1 GB | GPUs for attention, system RAM for experts | 14.4 tok/s measured (Gribben: 7), thinking on | Best answers, RAG answers, facts, harder reasoning |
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

Use tmux with two halves (`tmux new -A -s test`, then **Ctrl+Space, v**): the server runs in the left half, requests go from the right half (**Ctrl+Alt+Left / Right** to move). Wait for `server is listening` before sending a request. Stop the server with Ctrl+C before the next tier.

**Thinking:** Qwen models "think" (write hidden reasoning) before answering. `--reasoning-budget 0` turns that off. The `fast` and `code` tests below run with thinking off, which is how the server will run them (decision D10).

**Tier: code (fully on both GPUs, thinking off)**

```bash
/opt/llama.cpp/bin/llama-server -m /srv/llm/models/code.gguf \
  -ngl 99 -sm layer -t 2 -c 8192 --port 8099 --reasoning-budget 0 2>&1 | tee ~/test-code.log
```

**Tier: fast** (thinking off): same command with `fast.gguf` and `~/test-fast.log`.

**Tier: quality (attention on GPUs, experts on CPU, thinking on).** Loading 21 GB takes a minute or two:

```bash
/opt/llama.cpp/bin/llama-server -m /srv/llm/models/quality.gguf \
  -ngl 99 --n-cpu-moe 99 -sm layer -t 12 -c 16384 --port 8099 2>&1 | tee ~/test-quality.log
```

**Test request (right half):**

```bash
curl -s http://127.0.0.1:8099/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"messages":[{"role":"user","content":"In two sentences, what is a Mac Pro 6,1?"}]}' \
  | jq -r '.choices[0].message.content, .timings'
```

The `timings` block shows `prompt_per_second` (reading speed), `predicted_per_second` (generation speed) and `predicted_n` (tokens written, including hidden thinking). With only a 24-token prompt the reading speed is not meaningful; Phase 7 measures it properly.

**Results on this machine (2026-12-09, llama.cpp b13120):**

| Tier | Thinking | Tokens | Time | Generation | Accuracy of the answer |
|---|---|---|---|---|---|
| `fast` | off | 68 | 2.6 s | 25.7 tok/s | Mostly wrong |
| `code` | off | 70 | 3.7 s | 18.6 tok/s | Several errors |
| `code` | on | 3,205 | 3.0 min | 17.5 tok/s | Mostly right |
| `quality` | on | 1,706 | 2.0 min | 14.4 tok/s | Best; 2 invented details |

**Lesson:** small models answer fast without thinking but make up facts. Use `fast` for titles, summaries and rewording text you give it; `code` for code and agent loops; `quality` or RAG (documents in Open WebUI) when facts matter.

**What the flags mean:**

| Flag | Meaning |
|---|---|
| `-ngl 99` | Put all layers on the GPUs |
| `-sm layer` | Split the layers across both GPUs |
| `--n-cpu-moe 99` | Keep the expert weights of all layers in system RAM |
| `-t 2` / `-t 12` | CPU threads. GPU-only tiers need few (extra threads just wait); the quality tier needs all 12 physical cores |
| `-c` | Context size in tokens. Larger uses more memory |
| `--reasoning-budget 0` | Turn the thinking step off |

**Watch the GPUs while a request runs** (in a third pane): `watch -n 1 'cat /sys/class/drm/card*/device/gpu_busy_percent /sys/class/drm/card*/device/mem_info_vram_used'`.

**Check the build uses AVX but not AVX2 or FMA.** This llama.cpp version does not print a `system_info` CPU line by default, so check the program itself:

```bash
objdump -d /opt/llama.cpp/bin/llama-server | grep -cE 'vfmadd|vfmsub|vpbroadcast[bwdq]|vpermd|vinserti128|vextracti128|vpgather'
objdump -d /opt/llama.cpp/bin/llama-server | grep -cE 'vmulps|vaddps'
```

**Expected:** `0` for the first (no AVX2/FMA instructions this CPU lacks), a large number for the second (plain AVX is used). Result on 2026-12-09: `0` and `3141`.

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
