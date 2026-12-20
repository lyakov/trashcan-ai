# Benchmarks

`scripts/bench.sh` appends results below. Compare new runs against the baseline before accepting an update.

## Reference numbers from the inspiration sources (not measured here)

| Source | Hardware | Model | pp512 tok/s | tg128 tok/s |
|---|---|---|---|---|
| Gribben | 2 x D700, Vulkan | Qwen2.5-Coder-7B-Instruct Q4_K_M | n/a | 21.39 |
| Gribben | 2 x D700, Vulkan | Qwen3.5-9B Q4_K_M | n/a | 19.04 |
| Gribben | 2 x D700, Vulkan + CPU | Qwen3.6-35B-A3B Q4_K_M | n/a | 7.04 |
| TrashCanAI | 2 x D500, Vulkan | Qwen2.5-Coder-7B Q4_K_M | 74.4 | 13.0 |
| TrashCanAI | CPU only, THP | Qwen2.5-Coder-32B Q4_K_M | 9.06 | 2.53 |

## Results on this machine

### llama-bench fast: 2026-12-19 05:16, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ngl 99, split layer, threads 2, fa 0 

| model                          |       size |     params | backend    | ngl | threads |  fa |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ------: | --: | --------------: | -------------------: |
| qwen35 4B Q4_K - Medium        |   2.54 GiB |     4.21 B | Vulkan     |  99 |       2 |   0 |           pp512 |        273.44 ± 0.03 |
| qwen35 4B Q4_K - Medium        |   2.54 GiB |     4.21 B | Vulkan     |  99 |       2 |   0 |           tg128 |         27.64 ± 0.01 |

build: 1352b6e50 (13120)

### llama-bench code: 2026-12-19 05:17, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ngl 99, split layer, threads 2, fa 0 

| model                          |       size |     params | backend    | ngl | threads |  fa |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ------: | --: | --------------: | -------------------: |
| qwen35 9B Q4_K - Medium        |   5.28 GiB |     8.95 B | Vulkan     |  99 |       2 |   0 |           pp512 |        147.47 ± 0.01 |
| qwen35 9B Q4_K - Medium        |   5.28 GiB |     8.95 B | Vulkan     |  99 |       2 |   0 |           tg128 |         19.65 ± 0.03 |

build: 1352b6e50 (13120)

### llama-bench quality: 2026-12-19 05:17, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ngl 99, split layer, threads 12, fa 0 -ncmoe 99

| model                          |       size |     params | backend    | ngl |  n_cpu_moe |  fa |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ---------: | --: | --------------: | -------------------: |
| qwen35moe 35B.A3B Q4_K - Medium |  20.60 GiB |    34.66 B | Vulkan     |  99 |         99 |   0 |           pp512 |         86.32 ± 1.27 |
| qwen35moe 35B.A3B Q4_K - Medium |  20.60 GiB |    34.66 B | Vulkan     |  99 |         99 |   0 |           tg128 |         16.03 ± 0.17 |

build: 1352b6e50 (13120)

_Four earlier time-to-first-token attempts (05:24 to 05:28) are removed: the first script version stopped silently before the server was ready, and one run reused the server's prompt cache (4 tokens read). Fixed in `bench.sh` on 2026-12-19._

### Time to first token: 2026-12-19 05:31, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ~4k-token prompt, non-streaming, via http://127.0.0.1:8080

| Tier | Prompt tokens | Prompt time (s) | Prompt tok/s | Gen tok/s |
|---|---|---|---|---|
| code | 5360 | 28.1 | 190 | 17.9 |
| quality | 5360 | 62.6 | 85 | 13.8 |

### Time to first token: 2026-12-19 05:32, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ~4k-token prompt, non-streaming, via http://127.0.0.1:8080

| Tier | Prompt tokens | Prompt time (s) | Prompt tok/s | Gen tok/s |
|---|---|---|---|---|
| code | 5360 | 28.1 | 190 | 18 |
| quality | 5360 | 62.2 | 86 | 13.3 |

### llama-bench quality: 2026-12-19 05:42, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ngl 99, split layer, threads 12, fa 0 -ncmoe 30

| model                          |       size |     params | backend    | ngl |  n_cpu_moe |  fa |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ---------: | --: | --------------: | -------------------: |
| qwen35moe 35B.A3B Q4_K - Medium |  20.60 GiB |    34.66 B | Vulkan     |  99 |         30 |   0 |           pp512 |         66.99 ± 0.78 |
| qwen35moe 35B.A3B Q4_K - Medium |  20.60 GiB |    34.66 B | Vulkan     |  99 |         30 |   0 |           tg128 |         16.81 ± 0.11 |

build: 1352b6e50 (13120)

### llama-bench quality: 2026-12-19 05:43, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ngl 99, split layer, threads 12, fa 0 -ncmoe 24

| model                          |       size |     params | backend    | ngl |  n_cpu_moe |  fa |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ---------: | --: | --------------: | -------------------: |
| qwen35moe 35B.A3B Q4_K - Medium |  20.60 GiB |    34.66 B | Vulkan     |  99 |         24 |   0 |           pp512 |         58.40 ± 0.06 |
| qwen35moe 35B.A3B Q4_K - Medium |  20.60 GiB |    34.66 B | Vulkan     |  99 |         24 |   0 |           tg128 |          9.94 ± 0.07 |

build: 1352b6e50 (13120)

### llama-bench quality: 2026-12-19 05:44, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ngl 99, split layer, threads 12, fa 0 -ncmoe 18

| model                          |       size |     params | backend    | ngl |  n_cpu_moe |  fa |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ---------: | --: | --------------: | -------------------: |
| qwen35moe 35B.A3B Q4_K - Medium |  20.60 GiB |    34.66 B | Vulkan     |  99 |         18 |   0 |           pp512 |         54.78 ± 0.00 |
| qwen35moe 35B.A3B Q4_K - Medium |  20.60 GiB |    34.66 B | Vulkan     |  99 |         18 |   0 |           tg128 |          8.68 ± 0.05 |

build: 1352b6e50 (13120)

### GPU power level auto (test, 2026-12-19 power-level-test.sh): compare with the high-level runs above

### llama-bench code: 2026-12-19 12:50, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ngl 99, split layer, threads 2, fa 0 

| model                          |       size |     params | backend    | ngl | threads |  fa |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ------: | --: | --------------: | -------------------: |
| qwen35 9B Q4_K - Medium        |   5.28 GiB |     8.95 B | Vulkan     |  99 |       2 |   0 |           pp512 |        147.48 ± 0.00 |
| qwen35 9B Q4_K - Medium        |   5.28 GiB |     8.95 B | Vulkan     |  99 |       2 |   0 |           tg128 |         19.65 ± 0.01 |

build: 1352b6e50 (13120)

### llama-bench quality: 2026-12-19 12:51, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ngl 99, split layer, threads 12, fa 0 -ncmoe 99

| model                          |       size |     params | backend    | ngl |  n_cpu_moe |  fa |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ---------: | --: | --------------: | -------------------: |
| qwen35moe 35B.A3B Q4_K - Medium |  20.60 GiB |    34.66 B | Vulkan     |  99 |         99 |   0 |           pp512 |         84.75 ± 0.70 |
| qwen35moe 35B.A3B Q4_K - Medium |  20.60 GiB |    34.66 B | Vulkan     |  99 |         99 |   0 |           tg128 |         15.06 ± 0.37 |

build: 1352b6e50 (13120)

#### Power level high vs auto (idle 60 s averages from the dashboard; speed from llama-bench)

| Measure | high | auto |
|---|---|---|
| Idle system power (SMC) | 152 W | 70 W |
| Idle GPU power (SMC) | 106 W | 24 W |
| Idle hottest GPU | 59 C | 53 C |
| code pp512 / tg128 | 147.5 / 19.7 (Phase 7) | 147.48 / 19.65 |
| quality pp512 / tg128 | 86.3 / 16.0 (Phase 7) | 84.75 / 15.06 |

### GPU power level auto (test, 2026-12-19 power-level-test.sh): compare with the high-level runs above

### llama-bench code: 2026-12-19 21:03, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ngl 99, split layer, threads 2, fa 0 

| model                          |       size |     params | backend    | ngl | threads |  fa |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ------: | --: | --------------: | -------------------: |
| qwen35 9B Q4_K - Medium        |   5.28 GiB |     8.95 B | Vulkan     |  99 |       2 |   0 |           pp512 |        147.46 ± 0.02 |
| qwen35 9B Q4_K - Medium        |   5.28 GiB |     8.95 B | Vulkan     |  99 |       2 |   0 |           tg128 |         19.61 ± 0.00 |

build: 1352b6e50 (13120)

### llama-bench quality: 2026-12-19 21:03, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ngl 99, split layer, threads 12, fa 0 -ncmoe 99

| model                          |       size |     params | backend    | ngl |  n_cpu_moe |  fa |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ---------: | --: | --------------: | -------------------: |
| qwen35moe 35B.A3B Q4_K - Medium |  20.60 GiB |    34.66 B | Vulkan     |  99 |         99 |   0 |           pp512 |         85.04 ± 0.33 |
| qwen35moe 35B.A3B Q4_K - Medium |  20.60 GiB |    34.66 B | Vulkan     |  99 |         99 |   0 |           tg128 |         15.33 ± 0.13 |

build: 1352b6e50 (13120)

#### Power level high vs auto (idle 60 s averages from the dashboard; speed from llama-bench)

| Measure | high | auto |
|---|---|---|
| Idle system power (SMC) | 145 W | 70 W |
| Idle GPU power (SMC) | 100 W | 23 W |
| Idle hottest GPU | 45 C | 44 C |
| code pp512 / tg128 | 147.5 / 19.7 (Phase 7) | 147.46 / 19.61 |
| quality pp512 / tg128 | 86.3 / 16.0 (Phase 7) | 85.04 / 15.33 |

### llama-bench fast: 2026-12-19 21:16, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ngl 99, split layer, threads 2, fa 0,1 

| model                          |       size |     params | backend    | ngl | threads |  fa |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ------: | --: | --------------: | -------------------: |
| qwen35 4B Q4_K - Medium        |   2.54 GiB |     4.21 B | Vulkan     |  99 |       2 |   0 |           pp512 |        273.34 ± 0.03 |
| qwen35 4B Q4_K - Medium        |   2.54 GiB |     4.21 B | Vulkan     |  99 |       2 |   0 |           tg128 |         27.51 ± 0.04 |
| qwen35 4B Q4_K - Medium        |   2.54 GiB |     4.21 B | Vulkan     |  99 |       2 |   1 |           pp512 |        267.31 ± 0.09 |
| qwen35 4B Q4_K - Medium        |   2.54 GiB |     4.21 B | Vulkan     |  99 |       2 |   1 |           tg128 |         26.22 ± 0.02 |

build: 1352b6e50 (13120)

### llama-bench fast: 2026-12-19 21:17, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ngl 99, split tensor, threads 2, fa 1 

| model                          |       size |     params | backend    | ngl | threads |     sm |  fa |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ------: | -----: | --: | --------------: | -------------------: |
| qwen35 4B Q4_K - Medium        |   2.54 GiB |     4.21 B | Vulkan     |  99 |       2 | tensor |   1 |           pp512 |        450.18 ± 0.85 |
| qwen35 4B Q4_K - Medium        |   2.54 GiB |     4.21 B | Vulkan     |  99 |       2 | tensor |   1 |           tg128 |         28.14 ± 0.31 |

build: 1352b6e50 (13120)

### llama-bench code: 2026-12-19 21:17, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ngl 99, split layer, threads 2, fa 0,1 

| model                          |       size |     params | backend    | ngl | threads |  fa |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ------: | --: | --------------: | -------------------: |
| qwen35 9B Q4_K - Medium        |   5.28 GiB |     8.95 B | Vulkan     |  99 |       2 |   0 |           pp512 |        147.47 ± 0.02 |
| qwen35 9B Q4_K - Medium        |   5.28 GiB |     8.95 B | Vulkan     |  99 |       2 |   0 |           tg128 |         19.62 ± 0.02 |
| qwen35 9B Q4_K - Medium        |   5.28 GiB |     8.95 B | Vulkan     |  99 |       2 |   1 |           pp512 |        145.69 ± 0.06 |
| qwen35 9B Q4_K - Medium        |   5.28 GiB |     8.95 B | Vulkan     |  99 |       2 |   1 |           tg128 |         18.91 ± 0.01 |

build: 1352b6e50 (13120)

### llama-bench code: 2026-12-19 21:18, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ngl 99, split tensor, threads 2, fa 1 

| model                          |       size |     params | backend    | ngl | threads |     sm |  fa |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ------: | -----: | --: | --------------: | -------------------: |
| qwen35 9B Q4_K - Medium        |   5.28 GiB |     8.95 B | Vulkan     |  99 |       2 | tensor |   1 |           pp512 |        253.20 ± 0.14 |
| qwen35 9B Q4_K - Medium        |   5.28 GiB |     8.95 B | Vulkan     |  99 |       2 | tensor |   1 |           tg128 |         24.23 ± 0.50 |

build: 1352b6e50 (13120)

### llama-bench quality: 2026-12-19 21:19, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ngl 99, split layer, threads 12, fa 0,1 -ncmoe 99

| model                          |       size |     params | backend    | ngl |  n_cpu_moe |  fa |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ---------: | --: | --------------: | -------------------: |
| qwen35moe 35B.A3B Q4_K - Medium |  20.60 GiB |    34.66 B | Vulkan     |  99 |         99 |   0 |           pp512 |         85.92 ± 1.10 |
| qwen35moe 35B.A3B Q4_K - Medium |  20.60 GiB |    34.66 B | Vulkan     |  99 |         99 |   0 |           tg128 |         14.76 ± 0.34 |
| qwen35moe 35B.A3B Q4_K - Medium |  20.60 GiB |    34.66 B | Vulkan     |  99 |         99 |   1 |           pp512 |         85.11 ± 0.27 |
| qwen35moe 35B.A3B Q4_K - Medium |  20.60 GiB |    34.66 B | Vulkan     |  99 |         99 |   1 |           tg128 |         13.80 ± 0.22 |

build: 1352b6e50 (13120)

### llama-bench quality: 2026-12-19 21:21, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ngl 99, split tensor, threads 12, fa 1 -ncmoe 99

| model                          |       size |     params | backend    | ngl |  n_cpu_moe |     sm |  fa |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ---------: | -----: | --: | --------------: | -------------------: |
| qwen35moe 35B.A3B Q4_K - Medium |  20.60 GiB |    34.66 B | Vulkan     |  99 |         99 | tensor |   1 |           pp512 |         77.52 ± 1.34 |
| qwen35moe 35B.A3B Q4_K - Medium |  20.60 GiB |    34.66 B | Vulkan     |  99 |         99 | tensor |   1 |           tg128 |         11.61 ± 0.25 |

build: 1352b6e50 (13120)

### Perplexity check fast: 2026-12-19 21:23, llama.cpp b13120

Text: README.md + docs/0*.md, 12 chunks of 512 tokens, threads 2 

| Split | Flash attention | PPL | Diff vs first row | Time (s) | Verdict |
|---|---|---|---|---|---|
| layer | 0 | 9.1248 | +0.00% | 25 | OK |
| layer | 1 | 9.1247 | -0.00% | 25 | OK |
| tensor | 1 | 9.1247 | -0.00% | 20 | OK |

### Perplexity check code: 2026-12-19 21:25, llama.cpp b13120

Text: README.md + docs/0*.md, 12 chunks of 512 tokens, threads 2 

| Split | Flash attention | PPL | Diff vs first row | Time (s) | Verdict |
|---|---|---|---|---|---|
| layer | 0 | 7.6204 | +0.00% | 42 | OK |
| layer | 1 | 7.6205 | +0.00% | 43 | OK |
| tensor | 1 | 7.6205 | +0.00% | 31 | OK |

### Perplexity check quality: 2026-12-19 21:29, llama.cpp b13120

Text: README.md + docs/0*.md, 12 chunks of 512 tokens, threads 12 -ncmoe 99

| Split | Flash attention | PPL | Diff vs first row | Time (s) | Verdict |
|---|---|---|---|---|---|
| layer | 0 | 6.4851 | +0.00% | 90 | OK |
| layer | 1 | 6.4852 | +0.00% | 92 | OK |
| tensor | 1 | 6.4955 | +0.16% | 86 | OK |

### Time to first token: 2026-12-19 21:34, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ~4k-token prompt, non-streaming, via http://127.0.0.1:8080

| Tier | Prompt tokens | Prompt time (s) | Prompt tok/s | Gen tok/s |
|---|---|---|---|---|
| code | 5360 | 22.9 | 233 | 22.8 |
| quality | 5360 | 68.3 | 78 | 14.5 |
| model                          |       size |     params | backend    | ngl |  n_cpu_moe |  fa |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ---------: | --: | --------------: | -------------------: |
| qwen35moe 35B.A3B Q4_K - Medium |  20.60 GiB |    34.66 B | Vulkan     |  99 |         99 |   0 |   pp512 @ d4096 |         77.41 ± 0.58 |
| qwen35moe 35B.A3B Q4_K - Medium |  20.60 GiB |    34.66 B | Vulkan     |  99 |         99 |   0 |    tg64 @ d4096 |         14.29 ± 0.05 |
| qwen35moe 35B.A3B Q4_K - Medium |  20.60 GiB |    34.66 B | Vulkan     |  99 |         99 |   1 |   pp512 @ d4096 |         76.66 ± 0.97 |
| qwen35moe 35B.A3B Q4_K - Medium |  20.60 GiB |    34.66 B | Vulkan     |  99 |         99 |   1 |    tg64 @ d4096 |         13.84 ± 0.81 |

build: 1352b6e50 (13120)

### Time to first token: 2026-12-19 21:45, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ~4k-token prompt, non-streaming, via http://127.0.0.1:8080

| Tier | Prompt tokens | Prompt time (s) | Prompt tok/s | Gen tok/s |
|---|---|---|---|---|
| code | 5360 | 22.9 | 233 | 23.2 |
| quality | 5360 | 67.3 | 79 | 14 |

### Time to first token: 2026-12-19 21:48, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ~4k-token prompt, non-streaming, via http://127.0.0.1:8080

| Tier | Prompt tokens | Prompt time (s) | Prompt tok/s | Gen tok/s |
|---|---|---|---|---|
| code | 5360 | 22.9 | 233 | 23.3 |
| quality | 5360 | 62.2 | 86 | 14.3 |
