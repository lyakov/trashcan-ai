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

### llama-bench try-maple: 2026-12-19 22:22, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ngl 99, split layer, threads 2, fa 0,1 

| model                          |       size |     params | backend    | ngl | threads |  fa |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ------: | --: | --------------: | -------------------: |
| maple 20B TQ1_0 - 1.69 bpw ternary |   4.64 GiB |    20.21 B | Vulkan     |  99 |       2 |   0 |           pp512 |        345.77 ± 2.53 |
| maple 20B TQ1_0 - 1.69 bpw ternary |   4.64 GiB |    20.21 B | Vulkan     |  99 |       2 |   0 |           tg128 |         42.70 ± 0.18 |
| maple 20B TQ1_0 - 1.69 bpw ternary |   4.64 GiB |    20.21 B | Vulkan     |  99 |       2 |   1 |           pp512 |        336.05 ± 9.69 |
| maple 20B TQ1_0 - 1.69 bpw ternary |   4.64 GiB |    20.21 B | Vulkan     |  99 |       2 |   1 |           tg128 |         38.26 ± 0.15 |

build: 1352b6e50 (13120)

### llama-bench try-maple: 2026-12-19 22:23, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ngl 99, split tensor, threads 2, fa 1 

| model                          |       size |     params | backend    | ngl | threads |     sm |  fa |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ------: | -----: | --: | --------------: | -------------------: |
| maple 20B TQ1_0 - 1.69 bpw ternary |   4.64 GiB |    20.21 B | Vulkan     |  99 |       2 | tensor |   1 |           pp512 |        538.85 ± 3.25 |
| maple 20B TQ1_0 - 1.69 bpw ternary |   4.64 GiB |    20.21 B | Vulkan     |  99 |       2 | tensor |   1 |           tg128 |         32.08 ± 0.16 |

build: 1352b6e50 (13120)

### llama-bench try-gemma: 2026-12-19 22:23, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ngl 99, split layer, threads 12, fa 0,1 -ncmoe 99

| model                          |       size |     params | backend    | ngl |  n_cpu_moe |  fa |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ---------: | --: | --------------: | -------------------: |
| gemma4 26B.A4B Q4_K - Medium   |  15.77 GiB |    25.23 B | Vulkan     |  99 |         99 |   0 |           pp512 |         89.69 ± 1.70 |
| gemma4 26B.A4B Q4_K - Medium   |  15.77 GiB |    25.23 B | Vulkan     |  99 |         99 |   0 |           tg128 |         12.41 ± 0.45 |
| gemma4 26B.A4B Q4_K - Medium   |  15.77 GiB |    25.23 B | Vulkan     |  99 |         99 |   1 |           pp512 |         86.24 ± 0.46 |
| gemma4 26B.A4B Q4_K - Medium   |  15.77 GiB |    25.23 B | Vulkan     |  99 |         99 |   1 |           tg128 |          9.94 ± 0.14 |

build: 1352b6e50 (13120)

### llama-bench try-gemma: 2026-12-19 22:25, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ngl 0, split layer, threads 12, fa 0 

| model                          |       size |     params | backend    | ngl |  fa |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | --: | --------------: | -------------------: |
| gemma4 26B.A4B Q4_K - Medium   |  15.77 GiB |    25.23 B | Vulkan     |   0 |   0 |           pp512 |         79.71 ± 1.75 |
| gemma4 26B.A4B Q4_K - Medium   |  15.77 GiB |    25.23 B | Vulkan     |   0 |   0 |           tg128 |         12.00 ± 0.02 |

build: 1352b6e50 (13120)

### llama-bench try-qwen4: 2026-12-19 22:26, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ngl 99, split layer, threads 12, fa 0,1 -ncmoe 99

| model                          |       size |     params | backend    | ngl |  n_cpu_moe |  fa |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ---------: | --: | --------------: | -------------------: |

### llama-bench try-qwen4: 2026-12-19 22:26, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ngl 0, split layer, threads 12, fa 0 

| model                          |       size |     params | backend    | ngl |  fa |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | --: | --------------: | -------------------: |

### Perplexity check try-maple: 2026-12-19 22:27, llama.cpp b13120

Text: README.md + docs/0*.md, 12 chunks of 512 tokens, threads 2 

| Split | Flash attention | PPL | Diff vs first row | Time (s) | Verdict |
|---|---|---|---|---|---|
| layer | 0 | 42.3045 | +0.00% | 21 | OK |
| layer | 1 | 42.4378 | +0.32% | 22 | OK |
| tensor | 1 | 42.3941 | +0.21% | 17 | OK |

### Perplexity check try-gemma: 2026-12-19 22:30, llama.cpp b13120

Text: README.md + docs/0*.md, 12 chunks of 512 tokens, threads 12 -ncmoe 99

| Split | Flash attention | PPL | Diff vs first row | Time (s) | Verdict |
|---|---|---|---|---|---|
| layer | 0 | 308.0244 | +0.00% | 81 | OK |
| layer | 1 | 299.2991 | -2.83% | 85 | CHECK |

### Perplexity check try-qwen4: 2026-12-19 22:30, llama.cpp b13120

Text: README.md + docs/0*.md, 12 chunks of 512 tokens, threads 12 -ncmoe 99

| Split | Flash attention | PPL | Diff vs first row | Time (s) | Verdict |
|---|---|---|---|---|---|
| layer | 0 | failed | n/a | 0 | WRONG |
| layer | 1 | failed | n/a | 0 | WRONG |

### llama-bench try-qwen4: 2026-12-19 22:38, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ngl 99, split layer, threads 12, fa 0,1 -ncmoe 99

| model                          |       size |     params | backend    | ngl |  n_cpu_moe |  fa |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ---------: | --: | --------------: | -------------------: |
| qwen4exp 35B.A3B Q4_K - Medium |  32.76 GiB |    56.38 B | Vulkan     |  99 |         99 |   0 |           pp512 |         89.23 ± 1.84 |
| qwen4exp 35B.A3B Q4_K - Medium |  32.76 GiB |    56.38 B | Vulkan     |  99 |         99 |   0 |           tg128 |         12.02 ± 0.19 |
| qwen4exp 35B.A3B Q4_K - Medium |  32.76 GiB |    56.38 B | Vulkan     |  99 |         99 |   1 |           pp512 |         89.45 ± 0.30 |
| qwen4exp 35B.A3B Q4_K - Medium |  32.76 GiB |    56.38 B | Vulkan     |  99 |         99 |   1 |           tg128 |         11.28 ± 0.15 |

build: 1352b6e50 (13120)

### llama-bench try-qwen4: 2026-12-19 22:40, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ngl 0, split layer, threads 12, fa 0 

| model                          |       size |     params | backend    | ngl |  fa |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | --: | --------------: | -------------------: |
| qwen4exp 35B.A3B Q4_K - Medium |  32.76 GiB |    56.38 B | Vulkan     |   0 |   0 |           pp512 |         79.78 ± 1.67 |
| qwen4exp 35B.A3B Q4_K - Medium |  32.76 GiB |    56.38 B | Vulkan     |   0 |   0 |           tg128 |          8.98 ± 0.13 |

build: 1352b6e50 (13120)

### Perplexity check try-qwen4: 2026-12-19 22:44, llama.cpp b13120

Text: README.md + docs/0*.md, 12 chunks of 512 tokens, threads 12 -ncmoe 99

| Split | Flash attention | PPL | Diff vs first row | Time (s) | Verdict |
|---|---|---|---|---|---|
| layer | 0 | 4.9275 | +0.00% | 100 | OK |
| layer | 1 | 4.9169 | -0.22% | 96 | OK |

### Time to first token: 2026-12-20 08:18, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ~4k-token prompt, non-streaming, via http://127.0.0.1:8080

| Tier | Prompt tokens | Prompt time (s) | Prompt tok/s | Gen tok/s |
|---|---|---|---|---|
| quality-next | 5373 | 59.6 | 90 | 10.4 |

### Summarization test (2026-12-20 08:55): input kept private, see D16 or the session notes for scores

| Tier | Seconds | Tokens written | tok/s | Thinking (characters) |
|---|---|---|---|---|
| fast | 15 | 245 | 27.4 | 0 |
| code | 20 | 263 | 24.4 | 0 |
| code-think | 169 | 3918 | 24 | 15589 |
| quality | 182 | 2358 | 14.1 | 9037 |
| quality-next | 98 | 941 | 11.2 | 2208 |

#### Summarization test scores (2026-12-20, scored by Claude; input and answers kept private)

Input: a short, sanitized 6-message work email thread (roles instead of names; no contacts, agency or vendor). Instruction: 3-sentence summary, action items with owner and due date, up to 3 risks, facts from the thread only. Six checks:
1 deadline and how late it is; 2 the slip between the two promised delivery days; 3 the stated cause; 4 a second, separate open item; 5 the escalation to senior leadership; 6 no invented or wrong details.

| Tier | Seconds | 1 | 2 | 3 | 4 | 5 | 6 | Score | Notes |
|---|---|---|---|---|---|---|---|---|---|
| fast | 15 | yes | no | yes | yes | no | **no** | 3 / 6 | Gave "Monday" a wrong calendar date. Duplicate action item |
| code | 20 | yes | partly | no | yes | yes | **no** | 3.5 / 6 | Same wrong date for "Monday". Speculated about scope creep |
| code-think | 169 | yes | no | no | yes | no | yes | 3 / 6 | Accurate but thin; thought for 15,600 characters |
| quality | 182 | yes | no | no | yes | yes | yes | 4 / 6 | Accurate; added the PM's own briefing as an action item |
| quality-next | 98 | yes | **yes** | yes | yes | yes | mostly | **5.5 / 6** | Only one to trace the full slip. Two small slips: cause attributed to the wrong sender, a 3-day slip called "one-day" |

Takeaways: `fast` and `code` (thinking off) are quick but turned a weekday into a wrong date, so do not use them for summaries where dates matter. `quality-next` was the most complete and took about half the time of `quality`.

### Summarization test (2026-12-20 09:52): input kept private, see D16 or the session notes for scores

| Tier | Seconds | Tokens written | tok/s | Thinking (characters) |
|---|---|---|---|---|
| quality | 533 | 6270 | 13.9 | 20114 |
| quality-next | 949 | 8439 | 9.7 | 16294 |

#### PMO meeting notes test scores (2026-12-20, scored by Claude; input and answers kept private)

Input: a sanitized 30-minute work meeting transcript (about 3,300 words; roles instead of names; no agency, system or vendor names). Instruction: condensed 10-section PMO notes format. Scored against the transcript: 6 discussion topics, 3 core decisions, about 10 real action items, and accuracy (who said what, no invented dates or numbers).

| Tier | Seconds | Tokens written | Topics | Decisions | Action items (correct owner) | Accuracy errors | Verdict |
|---|---|---|---|---|---|---|---|
| quality | 533 | 6,270 | 6 / 6 | 3 / 3 | 6 of 7 listed; 4 real items missing | 4: two statements put in the wrong speaker's mouth, one wrong action owner with an invented due date, one record range given as fact without an inference mark | Usable draft, needs checking |
| quality-next | 949 | 8,439 | 6 / 6 | 3 / 3 (plus 4 smaller ones) | 14 of 16 listed; 2 honestly marked "Not specified"; nothing real missing | 2: two statements put in the wrong speaker's mouth | More complete and accurate; long and slower |

Takeaway: on long input `quality-next` wrote 35% more and at 9.7 tok/s, so it took 1.8 times as long as `quality`, the reverse of the short-input tests. It handled the traps better: no calendar dates invented for weekdays, the uncertain record count kept as an estimate, missing owners marked as such.

### Notes pipeline with attribution check (2026-12-20 10:30): input and notes kept private

| Mode | Tier | Seconds | Tokens written | Quotes | OK | Wrong speaker | Not found | Too short |
|---|---|---|---|---|---|---|---|---|
| email | fast | 15 | 302 | 0 | 0 | 0 | 0 | 0 |
| email | code | 16 | 246 | 1 | 1 | 0 | 0 | 0 |
| email | quality | 463 | 6201 | 8 | 8 | 0 | 0 | 0 |
| email | quality-next | 287 | 2980 | 20 | 20 | 0 | 0 | 0 |

### Notes pipeline with attribution check (2026-12-20 11:00): input and notes kept private

| Mode | Tier | Seconds | Tokens written | Quotes | OK | Wrong speaker | Not found | Too short |
|---|---|---|---|---|---|---|---|---|
| meeting | quality | 735 | 9125 | 0 | 0 | 0 | 0 | 0 |
| meeting | quality-next | 1087 | 10000 | 5 | 5 | 0 | 0 | 0 |

Reading (Claude, 2026-12-20): email works: quality and quality-next tagged their claims and every quote checked OK (quality-next 20 of 20, in 287 s against 98 s without evidence). fast and code (thinking off) mostly ignored the evidence rule, so they cannot be checked. Meeting notes failed: quality wrote no tags at all, and quality-next hit the 10,000-token answer limit (cut off) after only 5 tags, none on decisions or action items. A 30-minute transcript plus thinking plus tagged notes does not fit one pass in a 16k context.

### Writing speed: 2026-12-20 12:31, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: short prompt and ~4k-token prompt, up to 700 tokens written, via http://127.0.0.1:8080

| Tier | Context | Tokens written | Writing tok/s | Drafted | Accepted | Acceptance |
|---|---|---|---|---|---|---|
| quality-next | short | 700 | 11.3 | 0 | 0 | - |
| quality-next | long | 700 | 10.4 | 0 | 0 | - |
| quality-next-mtp | short | 700 | 13 | 641 | 378 | 58% |
| quality-next-mtp | long | 700 | 12 | 656 | 370 | 56% |

### Notes pipeline with attribution check (2026-12-20 13:39): input and notes kept private

| Mode | Tier | Seconds | Tokens written | Items extracted | Items verified | Items needing review | Quotes in final text | OK | Wrong speaker | Not found |
|---|---|---|---|---|---|---|---|---|---|---|
| meeting | quality | 1793 | 23659 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| meeting | quality-next | 1480 | 19914 | 10 | 10 | 0 | 39 | 39 | 0 | 0 |

### Notes pipeline with attribution check (2026-12-20 14:18): input and notes kept private

| Mode | Tier | Seconds | Tokens written | Items extracted | Items verified | Items needing review | Quotes in final text | OK | Wrong speaker | Not found |
|---|---|---|---|---|---|---|---|---|---|---|
| meeting | quality | 890 | 10724 | 28 | 9 | 19 | 9 | 9 | 0 | 0 |
| meeting | quality-next | 1176 | 15070 | 42 | 42 | 0 | 72 | 72 | 0 | 0 |

Reading (Claude, 2026-12-20): with thinking capped, both tiers extracted items from all 3 parts. quality-next covered every topic, decision and action in the meeting; all 42 items and all 72 quotes in the final notes checked OK, with owner and speaker kept apart correctly. quality's 19 "no evidence" items did have quotes, written as `@ [0:08]` or with "]" before the quote; the checker did not read those forms and now does. What the check cannot catch, seen in this run: a summary sentence that misstates its correct quote (a total given as the affected count), and an owner the transcript never names. Time: quality-next 1,176 s against 949 s for the unchecked single pass.

### Writing speed: 2026-12-20 15:51, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: short prompt and ~4k-token prompt, up to 700 tokens written, via http://127.0.0.1:8080

| Tier | Context | Tokens written | Writing tok/s | Drafted | Accepted | Acceptance |
|---|---|---|---|---|---|---|
| qn-ctx32k | short | 700 | 13.1 | 657 | 370 | 56% |
| qn-ctx32k | long | 700 | 11.6 | 675 | 361 | 53% |
| qn-cache2g | short | 700 | 7.9 | 662 | 368 | 55% |
| qn-cache2g | long | 700 | 6.9 | 660 | 369 | 55% |
| qn-cache4g | short | 700 | 10.5 | 673 | 362 | 53% |
| qn-cache4g | long | 700 | 9.9 | 630 | 384 | 60% |
| qn-onegpu | short | 700 | 13.6 | 620 | 388 | 62% |
| qn-onegpu | long | 700 | 12.1 | 652 | 372 | 57% |

### Time to first token: 2026-12-20 16:05, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ~4k-token prompt, non-streaming, via http://127.0.0.1:8080

| Tier | Prompt tokens | Prompt time (s) | Prompt tok/s | Gen tok/s |
|---|---|---|---|---|
| quality-next | 5373 | 63.1 | 85 | 11.3 |
| qn-ctx32k | 5373 | 63.1 | 85 | 13.4 |
| qn-cache2g | 5373 | 63.4 | 84 | 7 |
| qn-cache4g | 5373 | 62.6 | 85 | 9 |
| qn-onegpu | 5373 | 60.8 | 88 | 12 |

#### Memory bandwidth while writing (Phase 11.1, 2026-12-20)

Memory controller counters (`./scripts/membw.sh watch 240`) during `./scripts/bench.sh write quality-next` (13.0 and 12.5 tok/s written): total memory traffic median about 8 GB/s, maximum 9.5 GB/s (8 counters read). Compared with the reference measured on the same day (copy 31.0, triad 35.2 GB/s), writing uses about 25 to 30% of what the memory delivers. **Writing is limited by the CPU, not memory bandwidth.** (The read/write split from this first run is not valid; a script bug counted writes as reads. The total is correct. Fixed in `480a805`.)
### Memory bandwidth reference (2026-12-20 17:45)

STREAM-style test, 12 threads, 4 x 16 GB DDR3-1866: copy 30.8 GB/s, triad 35.4 GB/s (theoretical peak about 59.7 GB/s).

### Writing speed: 2026-12-20 17:50, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: short prompt and ~4k-token prompt, up to 700 tokens written, via http://127.0.0.1:8080

| Tier | Context | Tokens written | Writing tok/s | Drafted | Accepted | Acceptance |
|---|---|---|---|---|---|---|
| quality-next | short | 700 | 13 | 654 | 371 | 56% |
| quality-next | long | 700 | 12.5 | 634 | 381 | 60% |

### Memory bandwidth reference (2026-12-20 18:01)

STREAM-style test, 12 threads, 4 x 16 GB DDR3-1866: copy 31.0 GB/s, triad 35.2 GB/s (theoretical peak about 59.7 GB/s).

### llama-bench quality-next: 2026-12-20 18:04, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ngl 99, split layer, threads 6,8,10,12,16, fa 0, p 0, n 128 -ncmoe 99

| model                          |       size |     params | backend    | ngl |  n_cpu_moe | threads |  fa |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ---------: | ------: | --: | --------------: | -------------------: |
| qwen4exp 35B.A3B Q4_K - Medium |  32.76 GiB |    56.38 B | Vulkan     |  99 |         99 |       6 |   0 |           tg128 |         10.98 ± 0.04 |
| qwen4exp 35B.A3B Q4_K - Medium |  32.76 GiB |    56.38 B | Vulkan     |  99 |         99 |       8 |   0 |           tg128 |         11.68 ± 0.01 |
| qwen4exp 35B.A3B Q4_K - Medium |  32.76 GiB |    56.38 B | Vulkan     |  99 |         99 |      10 |   0 |           tg128 |         12.02 ± 0.04 |
| qwen4exp 35B.A3B Q4_K - Medium |  32.76 GiB |    56.38 B | Vulkan     |  99 |         99 |      12 |   0 |           tg128 |         11.94 ± 0.19 |
| qwen4exp 35B.A3B Q4_K - Medium |  32.76 GiB |    56.38 B | Vulkan     |  99 |         99 |      16 |   0 |           tg128 |         11.44 ± 0.04 |

build: 1352b6e50 (13120)

### llama-bench quality-next: 2026-12-20 18:07, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ngl 99, split layer, threads 12, fa 0, p 2048, n 0 -ncmoe 99 -b 2048 -ub 256,512,1024,2048

| model                          |       size |     params | backend    | ngl |  n_cpu_moe | n_ubatch |  fa |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ---------: | -------: | --: | --------------: | -------------------: |
| qwen4exp 35B.A3B Q4_K - Medium |  32.76 GiB |    56.38 B | Vulkan     |  99 |         99 |      256 |   0 |          pp2048 |         68.26 ± 0.32 |
| qwen4exp 35B.A3B Q4_K - Medium |  32.76 GiB |    56.38 B | Vulkan     |  99 |         99 |      512 |   0 |          pp2048 |         92.08 ± 0.85 |
| qwen4exp 35B.A3B Q4_K - Medium |  32.76 GiB |    56.38 B | Vulkan     |  99 |         99 |     1024 |   0 |          pp2048 |        125.98 ± 1.06 |
| qwen4exp 35B.A3B Q4_K - Medium |  32.76 GiB |    56.38 B | Vulkan     |  99 |         99 |     2048 |   0 |          pp2048 |        157.44 ± 1.07 |

build: 1352b6e50 (13120)

### llama-bench quality-next: 2026-12-20 18:12, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ngl 99, split layer, threads 8,12,16,24, fa 0, p 2048, n 0 -ncmoe 99 -ub 512

| model                          |       size |     params | backend    | ngl |  n_cpu_moe | threads |  fa |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ---------: | ------: | --: | --------------: | -------------------: |
| qwen4exp 35B.A3B Q4_K - Medium |  32.76 GiB |    56.38 B | Vulkan     |  99 |         99 |       8 |   0 |          pp2048 |         94.93 ± 0.28 |
| qwen4exp 35B.A3B Q4_K - Medium |  32.76 GiB |    56.38 B | Vulkan     |  99 |         99 |      12 |   0 |          pp2048 |         93.33 ± 1.35 |
| qwen4exp 35B.A3B Q4_K - Medium |  32.76 GiB |    56.38 B | Vulkan     |  99 |         99 |      16 |   0 |          pp2048 |         92.90 ± 0.99 |
| qwen4exp 35B.A3B Q4_K - Medium |  32.76 GiB |    56.38 B | Vulkan     |  99 |         99 |      24 |   0 |          pp2048 |         94.92 ± 0.45 |

build: 1352b6e50 (13120)

### llama-bench quality-next: 2026-12-20 18:31, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ngl 99, split layer, threads 12, fa 0, p 4096, n 0 -ncmoe 99 -b 4096 -ub 4096

| model                          |       size |     params | backend    | ngl |  n_cpu_moe | n_batch | n_ubatch |  fa |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ---------: | ------: | -------: | --: | --------------: | -------------------: |
| qwen4exp 35B.A3B Q4_K - Medium |  32.76 GiB |    56.38 B | Vulkan     |  99 |         99 |    4096 |     4096 |   0 |          pp4096 |        179.05 ± 0.76 |

build: 1352b6e50 (13120)

### Time to first token: 2026-12-20 18:33, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ~4k-token prompt, non-streaming, via http://127.0.0.1:8080

| Tier | Prompt tokens | Prompt time (s) | Prompt tok/s | Gen tok/s |
|---|---|---|---|---|
| quality | 5360 | 62.6 | 85 | 13.6 |
| quality-ub2048 | 5360 | 34.8 | 153 | 13.5 |
| quality-next | 5373 | 63.3 | 84 | 12.6 |
| qn-ub2048 | 5373 | 40.6 | 132 | 13.2 |
| qn-ub4096 | 5373 | 37.9 | 141 | 14.1 |

### Writing speed: 2026-12-20 18:38, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: short prompt and ~4k-token prompt, up to 700 tokens written, via http://127.0.0.1:8080

| Tier | Context | Tokens written | Writing tok/s | Drafted | Accepted | Acceptance |
|---|---|---|---|---|---|---|
| qn-ub2048 | short | 700 | 12.9 | 649 | 374 | 57% |
| qn-ub2048 | long | 700 | 12 | 654 | 371 | 56% |
| qn-ub2048-d1 | short | 700 | 13.2 | 405 | 293 | 72% |
| qn-ub2048-d1 | long | 700 | 12.2 | 405 | 293 | 72% |
| qn-ub2048-d3 | short | 700 | 12.3 | 839 | 418 | 49% |
| qn-ub2048-d3 | long | 700 | 10.5 | 920 | 392 | 42% |

### Time to first token: 2026-12-20 18:50, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ~4k-token prompt, non-streaming, via http://127.0.0.1:8080

| Tier | Prompt tokens | Prompt time (s) | Prompt tok/s | Gen tok/s |
|---|---|---|---|---|
| quality | 5360 | 35 | 153 | 13.7 |
| quality-next | 5373 | 37.8 | 142 | 13.8 |

### Notes pipeline with attribution check (2026-12-20 19:33): input and notes kept private

| Mode | Tier | Seconds | Tokens written | Items extracted | Items verified | Items needing review | Quotes in final text | OK | Wrong speaker | Not found |
|---|---|---|---|---|---|---|---|---|---|---|
| meeting | quality-next | 1087 | 14776 | 50 | 49 | 1 | 44 | 43 | 0 | 0 |

Stage timings (model calls only; cleaning, splitting and checks take under a second):

| Tier | Stage | Seconds | Tokens written | Finish |
|---|---|---|---|---|
| quality-next | extract part-01 | 165 | 2214 | stop |
| quality-next | extract part-02 | 181 | 2502 | stop |
| quality-next | extract part-03 | 194 | 2700 | stop |
| quality-next | write notes | 547 | 7360 | stop |

Reading (Claude, 2026-12-20, after D19): 1,176 s to 1,087 s, only 8% faster. Reading the prompts was never the large part: the run wrote 14,776 tokens (thinking included) at about 13.5 tok/s, which accounts for about 1,090 s on its own. Run time is set by tokens written. To reach the 588 s target, the pipeline must write about 7,500 tokens or fewer for this meeting, half of today. Accuracy held: 49 of 50 items verified (1 sent to review), 43 of 44 quotes OK, 0 wrong speaker. Item and quote counts differ from the 14:18 run (42 / 72) because answers vary from run to run.

### Notes pipeline with attribution check (2026-12-20 21:51): input and notes kept private

| Mode | Tier | Seconds | Tokens written | Items extracted | Items verified | Items needing review | Quotes in final text | OK | Wrong speaker | Not found |
|---|---|---|---|---|---|---|---|---|---|---|
| meeting | quality-next | 911 | 12117 | 51 | 51 | 0 | 48 | 48 | 0 | 0 |

Stage timings (model calls only; cleaning, splitting and checks take under a second):

| Tier | Stage | Seconds | Tokens written | Finish |
|---|---|---|---|---|
| quality-next | extract part-01 | 182 | 2343 | stop |
| quality-next | extract part-02 | 190 | 2558 | stop |
| quality-next | extract part-03 | 192 | 2583 | stop |
| quality-next | write narrative | 347 | 4633 | stop |

### Notes pipeline with attribution check (2026-12-20 22:04): input and notes kept private

| Mode | Tier | Seconds | Tokens written | Items extracted | Items verified | Items needing review | Quotes in final text | OK | Wrong speaker | Not found |
|---|---|---|---|---|---|---|---|---|---|---|
| meeting | quality-next | 824 | 11385 | 48 | 48 | 0 | 45 | 45 | 0 | 0 |

Stage timings (model calls only; cleaning, splitting and checks take under a second):

| Tier | Stage | Seconds | Tokens written | Finish |
|---|---|---|---|---|
| quality-next | extract part-01 | 150 | 2063 | stop |
| quality-next | extract part-02 | 179 | 2474 | stop |
| quality-next | extract part-03 | 172 | 2624 | stop |
| quality-next | write narrative | 323 | 4224 | stop |

Reading (Claude, 2026-12-20, notes pipeline v2, Phase 11.4 A and B): 1,087 s to 911 s and 824 s (16 to 24% faster). Accuracy improved: 51 of 51 and 48 of 48 items verified, 0 to review, all final quotes OK, 0 wrong speaker. The narrative step wrote 4,224 to 4,633 tokens against 7,360 for the full notes before. Extract is unchanged at about 7,200 to 7,500 tokens: line IDs saved quote words, but the new severity and note columns used them up. At about 13.5 tok/s, 588 s needs about 7,900 tokens or fewer; the runs wrote 11,385 and 12,117. Thinking caps allow up to 7,000 of those tokens (1,500 per part, 2,500 for the narrative), so step C (lower caps) is next.

### Notes pipeline with attribution check (2026-12-20 22:25): input and notes kept private

| Mode | Tier | Seconds | Tokens written | Items extracted | Items verified | Items needing review | Quotes in final text | OK | Wrong speaker | Not found |
|---|---|---|---|---|---|---|---|---|---|---|
| meeting | quality-next | 612 | 8640 | 55 | 54 | 1 | 48 | 48 | 0 | 0 |

Stage timings (model calls only; cleaning, splitting and checks take under a second):

| Tier | Stage | Seconds | Tokens written | Finish |
|---|---|---|---|---|
| quality-next | extract part-01 | 118 | 1715 | stop |
| quality-next | extract part-02 | 127 | 1950 | stop |
| quality-next | extract part-03 | 123 | 1879 | stop |
| quality-next | write narrative | 244 | 3096 | stop |

### Notes pipeline with attribution check (2026-12-20 22:35): input and notes kept private

| Mode | Tier | Seconds | Tokens written | Items extracted | Items verified | Items needing review | Quotes in final text | OK | Wrong speaker | Not found |
|---|---|---|---|---|---|---|---|---|---|---|
| meeting | quality-next | 590 | 8248 | 49 | 49 | 0 | 45 | 45 | 0 | 0 |

Stage timings (model calls only; cleaning, splitting and checks take under a second):

| Tier | Stage | Seconds | Tokens written | Finish |
|---|---|---|---|---|
| quality-next | extract part-01 | 88 | 1247 | stop |
| quality-next | extract part-02 | 138 | 2013 | stop |
| quality-next | extract part-03 | 132 | 1980 | stop |
| quality-next | write narrative | 231 | 3008 | stop |

Reading (Claude, 2026-12-20, step C, thinking caps 800 / 1,000): 612 s and 590 s (v2 with the old caps: 824 to 911 s; first checked pipeline: 1,176 s). The 588 s target is met within run-to-run variation: half the time of the 1,176 s baseline. Accuracy held: 54 of 55 and 49 of 49 items verified (98% and 100%), all final quotes OK, 0 wrong speaker. Item counts (55, 49) are at or above the earlier range of 42 to 51, so lower caps did not drop items; the owner checked the newest notes and found them OK. Adopted as the new defaults.

### Time to first token: 2026-12-21 18:09, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ~4k-token prompt, non-streaming, via http://127.0.0.1:8080

| Tier | Prompt tokens | Prompt time (s) | Prompt tok/s | Gen tok/s |
|---|---|---|---|---|
| quality-next | 5373 | 37.6 | 142 | 14.2 |

### Notes pipeline with attribution check (2026-12-21 18:25): input and notes kept private

Run 20261221-181523-24b0, input e516e16925, 3151 words, prompt cache off, group repeat-1221.

| Mode | Tier | Seconds | Tokens written | Items extracted | Items verified | Items needing review | Quotes in final text | OK | Wrong speaker | Not found |
|---|---|---|---|---|---|---|---|---|---|---|
| meeting | quality-next | 617 | 7815 | 44 | 44 | 0 | 40 | 40 | 0 | 0 |

Stage timings (model calls only; cleaning, splitting and checks take under a second):

| Tier | Stage | Seconds | Tokens written | Finish |
|---|---|---|---|---|
| quality-next | extract part-01 | 122 | 1444 | stop |
| quality-next | extract part-02 | 134 | 1793 | stop |
| quality-next | extract part-03 | 144 | 1885 | stop |
| quality-next | write narrative | 216 | 2693 | stop |

### Notes pipeline with attribution check (2026-12-21 18:36): input and notes kept private

Run 20261221-182540-b468, input e516e16925, 3151 words, prompt cache off, group repeat-1221.

| Mode | Tier | Seconds | Tokens written | Items extracted | Items verified | Items needing review | Quotes in final text | OK | Wrong speaker | Not found |
|---|---|---|---|---|---|---|---|---|---|---|
| meeting | quality-next | 646 | 8227 | 51 | 51 | 0 | 48 | 48 | 0 | 0 |

Stage timings (model calls only; cleaning, splitting and checks take under a second):

| Tier | Stage | Seconds | Tokens written | Finish |
|---|---|---|---|---|
| quality-next | extract part-01 | 127 | 1570 | stop |
| quality-next | extract part-02 | 138 | 1797 | stop |
| quality-next | extract part-03 | 147 | 1970 | stop |
| quality-next | write narrative | 234 | 2890 | stop |

### Notes pipeline with attribution check (2026-12-21 18:47): input and notes kept private

Run 20261221-183626-8220, input e516e16925, 3151 words, prompt cache off, group repeat-1221.

| Mode | Tier | Seconds | Tokens written | Items extracted | Items verified | Items needing review | Quotes in final text | OK | Wrong speaker | Not found |
|---|---|---|---|---|---|---|---|---|---|---|
| meeting | quality-next | 637 | 8218 | 55 | 54 | 1 | 51 | 51 | 0 | 0 |

Stage timings (model calls only; cleaning, splitting and checks take under a second):

| Tier | Stage | Seconds | Tokens written | Finish |
|---|---|---|---|---|
| quality-next | extract part-01 | 129 | 1648 | stop |
| quality-next | extract part-02 | 143 | 1835 | stop |
| quality-next | extract part-03 | 144 | 1926 | stop |
| quality-next | write narrative | 221 | 2809 | stop |

### Notes pipeline with attribution check (2026-12-21 18:57): input and notes kept private

Run 20261221-184703-418a, input e516e16925, 3151 words, prompt cache off, group repeat-1221.

| Mode | Tier | Seconds | Tokens written | Items extracted | Items verified | Items needing review | Quotes in final text | OK | Wrong speaker | Not found |
|---|---|---|---|---|---|---|---|---|---|---|
| meeting | quality-next | 630 | 7969 | 46 | 46 | 0 | 43 | 43 | 0 | 0 |

Stage timings (model calls only; cleaning, splitting and checks take under a second):

| Tier | Stage | Seconds | Tokens written | Finish |
|---|---|---|---|---|
| quality-next | extract part-01 | 116 | 1385 | stop |
| quality-next | extract part-02 | 130 | 1656 | stop |
| quality-next | extract part-03 | 151 | 1991 | stop |
| quality-next | write narrative | 232 | 2937 | stop |

### Notes pipeline with attribution check (2026-12-21 19:08): input and notes kept private

Run 20261221-185733-9e7a, input e516e16925, 3151 words, prompt cache off, group repeat-1221.

| Mode | Tier | Seconds | Tokens written | Items extracted | Items verified | Items needing review | Quotes in final text | OK | Wrong speaker | Not found |
|---|---|---|---|---|---|---|---|---|---|---|
| meeting | quality-next | 640 | 8194 | 51 | 49 | 2 | 47 | 47 | 0 | 0 |

Stage timings (model calls only; cleaning, splitting and checks take under a second):

| Tier | Stage | Seconds | Tokens written | Finish |
|---|---|---|---|---|
| quality-next | extract part-01 | 119 | 1423 | stop |
| quality-next | extract part-02 | 142 | 1849 | stop |
| quality-next | extract part-03 | 157 | 2020 | stop |
| quality-next | write narrative | 222 | 2902 | stop |

### Notes pipeline with attribution check (2026-12-21 19:36): input and notes kept private

Run 20261221-191441-939b, input cac4447e7b, 9053 words, prompt cache on, group unseen-1221.

| Mode | Tier | Seconds | Tokens written | Items extracted | Items verified | Items needing review | Quotes in final text | OK | Wrong speaker | Not found |
|---|---|---|---|---|---|---|---|---|---|---|
| meeting | quality-next | 1319 | 16246 | 102 | 102 | 0 | 98 | 98 | 0 | 0 |

Stage timings (model calls only; cleaning, splitting and checks take under a second):

| Tier | Stage | Seconds | Tokens written | Finish |
|---|---|---|---|---|
| quality-next | extract part-01 | 110 | 1301 | stop |
| quality-next | extract part-02 | 124 | 1576 | stop |
| quality-next | extract part-03 | 130 | 1682 | stop |
| quality-next | extract part-04 | 123 | 1493 | stop |
| quality-next | extract part-05 | 103 | 1242 | stop |
| quality-next | extract part-06 | 114 | 1404 | stop |
| quality-next | extract part-07 | 128 | 1705 | stop |
| quality-next | extract part-08 | 115 | 1394 | stop |
| quality-next | extract part-09 | 124 | 1615 | stop |
| quality-next | write narrative | 248 | 2834 | stop |

### Notes pipeline with attribution check (2026-12-21 19:56): input and notes kept private

Run 20261221-193640-126a, input f547922526, 8485 words, prompt cache on, group unseen-1221.

| Mode | Tier | Seconds | Tokens written | Items extracted | Items verified | Items needing review | Quotes in final text | OK | Wrong speaker | Not found |
|---|---|---|---|---|---|---|---|---|---|---|
| meeting | quality-next | 1164 | 14266 | 72 | 72 | 0 | 70 | 69 | 1 | 0 |

Stage timings (model calls only; cleaning, splitting and checks take under a second):

| Tier | Stage | Seconds | Tokens written | Finish |
|---|---|---|---|---|
| quality-next | extract part-01 | 116 | 1418 | stop |
| quality-next | extract part-02 | 104 | 1213 | stop |
| quality-next | extract part-03 | 121 | 1543 | stop |
| quality-next | extract part-04 | 97 | 1258 | stop |
| quality-next | extract part-05 | 77 | 893 | stop |
| quality-next | extract part-06 | 78 | 893 | stop |
| quality-next | extract part-07 | 106 | 1332 | stop |
| quality-next | extract part-08 | 113 | 1409 | stop |
| quality-next | extract part-09 | 117 | 1435 | stop |
| quality-next | write narrative | 234 | 2872 | stop |

### Monitoring overhead (2026-12-21 21:31), quality-next, 5 pairs

Off: trashcan-dash and trashcan-sensord stopped. On: both running plus a stand-in for one open page. Slowdown = (off - on) / off; positive means monitoring made it slower. Target: under 1%.

| Pair | Order | Read off | Read on | Read slowdown | Write off | Write on | Write slowdown |
|---|---|---|---|---|---|---|---|
| 1 | off-on | 143.2 | 143.2 | -0.0% | 14.30 | 12.56 | +12.2% |
| 2 | on-off | 144.0 | 142.6 | +1.0% | 13.82 | 12.46 | +9.8% |
| 3 | off-on | 143.2 | 142.5 | +0.5% | 13.32 | 13.41 | -0.7% |
| 4 | on-off | 143.0 | 142.8 | +0.2% | 13.78 | 13.36 | +3.0% |
| 5 | off-on | 144.2 | 143.2 | +0.7% | 13.76 | 12.64 | +8.1% |

- Reading: median slowdown +0.5%, range -0.0% to +1.0%: under 1% (spread of the off runs 0.8%)
- Writing: median slowdown +8.1%, range -0.7% to +12.2%: over 1% (spread of the off runs 7.1%)

### Notes pipeline with attribution check (2026-12-21 22:10): input and notes kept private

Run 20261221-215058-285d, input f547922526, 8485 words, prompt cache on, group unseen-1221-fix.

| Mode | Tier | Seconds | Tokens written | Items extracted | Items verified | Items needing review | Quotes in final text | OK | Wrong speaker | Not found |
|---|---|---|---|---|---|---|---|---|---|---|
| meeting | quality-next | 1175 | 14435 | 75 | 75 | 0 | 68 | 68 | 0 | 0 |

Stage timings (model calls only; cleaning, splitting and checks take under a second):

| Tier | Stage | Seconds | Tokens written | Finish |
|---|---|---|---|---|
| quality-next | extract part-01 | 119 | 1453 | stop |
| quality-next | extract part-02 | 103 | 1269 | stop |
| quality-next | extract part-03 | 126 | 1635 | stop |
| quality-next | extract part-04 | 98 | 1268 | stop |
| quality-next | extract part-05 | 85 | 987 | stop |
| quality-next | extract part-06 | 85 | 988 | stop |
| quality-next | extract part-07 | 106 | 1258 | stop |
| quality-next | extract part-08 | 104 | 1301 | stop |
| quality-next | extract part-09 | 112 | 1394 | stop |
| quality-next | write narrative | 236 | 2882 | stop |

### Time to first token: 2026-12-22 18:38, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ~4k-token prompt, non-streaming, via http://127.0.0.1:8080

| Tier | Prompt tokens | Prompt time (s) | Prompt tok/s | Gen tok/s |
|---|---|---|---|---|
| quality-next | 5373 | 37.7 | 142 | 13.3 |
| qn-t11 | 5373 | 37.7 | 142 | 14.3 |
| qn-t10 | 5373 | 38 | 141 | 14.5 |

### Writing speed: 2026-12-22 18:40, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: short prompt and ~4k-token prompt, up to 700 tokens written, via http://127.0.0.1:8080

| Tier | Context | Tokens written | Writing tok/s | Drafted | Accepted | Acceptance |
|---|---|---|---|---|---|---|
| quality-next | short | 700 | 12.5 | 670 | 364 | 54% |
| quality-next | long | 700 | 12.4 | 639 | 379 | 59% |
| qn-t11 | short | 700 | 12.8 | 665 | 366 | 55% |
| qn-t11 | long | 700 | 12.3 | 644 | 377 | 58% |
| qn-t10 | short | 700 | 12.9 | 648 | 375 | 57% |
| qn-t10 | long | 700 | 11.8 | 658 | 369 | 56% |

### Monitoring overhead (2026-12-22 19:37), qn-t11, 5 pairs

Off: trashcan-dash and trashcan-sensord stopped. On: both running plus a stand-in for one open page. Slowdown = (off - on) / off; positive means monitoring made it slower. Target: under 1%.

| Pair | Order | Read off | Read on | Read slowdown | Write off | Write on | Write slowdown |
|---|---|---|---|---|---|---|---|
| 1 | off-on | 142.7 | 142.5 | +0.1% | 12.71 | 12.34 | +2.9% |
| 2 | on-off | 143.7 | 143.1 | +0.4% | 14.22 | 13.67 | +3.9% |
| 3 | off-on | 143.4 | 142.8 | +0.4% | 12.76 | 12.88 | -0.9% |
| 4 | on-off | 143.0 | 142.6 | +0.3% | 13.09 | 13.59 | -3.8% |
| 5 | off-on | 143.1 | 142.7 | +0.2% | 13.02 | 13.50 | -3.7% |

- Reading: median slowdown +0.3%, range +0.1% to +0.4%: under 1% (spread of the off runs 0.7%)
- Writing: median slowdown -0.9%, range -3.8% to +3.9%: inconclusive: run-to-run spread of the off runs is 11.6%

### Monitoring overhead (2026-12-22 19:49), qn-t10, 5 pairs

Off: trashcan-dash and trashcan-sensord stopped. On: both running plus a stand-in for one open page. Slowdown = (off - on) / off; positive means monitoring made it slower. Target: under 1%.

| Pair | Order | Read off | Read on | Read slowdown | Write off | Write on | Write slowdown |
|---|---|---|---|---|---|---|---|
| 1 | off-on | 142.1 | 141.6 | +0.4% | 12.78 | 13.07 | -2.3% |
| 2 | on-off | 142.5 | 142.4 | +0.1% | 13.28 | 13.19 | +0.7% |
| 3 | off-on | 142.9 | 142.9 | +0.0% | 12.66 | 13.91 | -9.9% |
| 4 | on-off | 142.5 | 142.9 | -0.3% | 12.84 | 13.26 | -3.3% |
| 5 | off-on | 142.5 | 142.6 | -0.1% | 13.11 | 13.14 | -0.2% |

- Reading: median slowdown +0.0%, range -0.3% to +0.4%: under 1% (spread of the off runs 0.6%)
- Writing: median slowdown -2.3%, range -9.9% to +0.7%: inconclusive: run-to-run spread of the off runs is 4.8%

### Notes pipeline with attribution check (2026-12-22 20:04): input and notes kept private

Run 20261222-195338-fd18, input e516e16925, 3151 words, prompt cache off, group threads-11.

| Mode | Tier | Seconds | Tokens written | Items extracted | Items verified | Items needing review | Quotes in final text | OK | Wrong speaker | Not found |
|---|---|---|---|---|---|---|---|---|---|---|
| meeting | qn-t11 | 623 | 7839 | 48 | 47 | 1 | 44 | 44 | 0 | 0 |

Stage timings (model calls only; cleaning, splitting and checks take under a second):

| Tier | Stage | Seconds | Tokens written | Finish |
|---|---|---|---|---|
| qn-t11 | extract part-01 | 126 | 1508 | stop |
| qn-t11 | extract part-02 | 146 | 1871 | stop |
| qn-t11 | extract part-03 | 144 | 1855 | stop |
| qn-t11 | write narrative | 207 | 2605 | stop |

### Notes pipeline with attribution check (2026-12-22 20:14): input and notes kept private

Run 20261222-200401-b1c3, input e516e16925, 3151 words, prompt cache off, group threads-11.

| Mode | Tier | Seconds | Tokens written | Items extracted | Items verified | Items needing review | Quotes in final text | OK | Wrong speaker | Not found |
|---|---|---|---|---|---|---|---|---|---|---|
| meeting | qn-t11 | 641 | 8288 | 55 | 55 | 0 | 53 | 53 | 0 | 0 |

Stage timings (model calls only; cleaning, splitting and checks take under a second):

| Tier | Stage | Seconds | Tokens written | Finish |
|---|---|---|---|---|
| qn-t11 | extract part-01 | 131 | 1693 | stop |
| qn-t11 | extract part-02 | 135 | 1762 | stop |
| qn-t11 | extract part-03 | 150 | 2054 | stop |
| qn-t11 | write narrative | 225 | 2779 | stop |

### Notes pipeline with attribution check (2026-12-22 20:25): input and notes kept private

Run 20261222-201442-2072, input e516e16925, 3151 words, prompt cache off, group threads-11.

| Mode | Tier | Seconds | Tokens written | Items extracted | Items verified | Items needing review | Quotes in final text | OK | Wrong speaker | Not found |
|---|---|---|---|---|---|---|---|---|---|---|
| meeting | qn-t11 | 624 | 7830 | 50 | 49 | 1 | 48 | 48 | 0 | 0 |

Stage timings (model calls only; cleaning, splitting and checks take under a second):

| Tier | Stage | Seconds | Tokens written | Finish |
|---|---|---|---|---|
| qn-t11 | extract part-01 | 123 | 1504 | stop |
| qn-t11 | extract part-02 | 143 | 1858 | stop |
| qn-t11 | extract part-03 | 136 | 1726 | stop |
| qn-t11 | write narrative | 221 | 2742 | stop |

### Time to first token: 2026-12-22 20:45, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ~4k-token prompt, non-streaming, via http://127.0.0.1:8080

| Tier | Prompt tokens | Prompt time (s) | Prompt tok/s | Gen tok/s |
|---|---|---|---|---|
| quality | 5373 | 37.6 | 142 | 11.8 |

### Perplexity check quality: 2026-12-24 10:13, llama.cpp b13120

Text: README.md + docs/0*.md, 12 chunks of 512 tokens, threads 12 -ncmoe 99

| Split | Flash attention | PPL | Diff vs first row | Time (s) | Verdict |
|---|---|---|---|---|---|
| layer | 0 | 4.6664 | +0.00% | 97 | OK |
| layer | 1 | 4.6652 | -0.03% | 99 | OK |

### Notes pipeline with attribution check (2026-12-24 10:56): input and notes kept private

Run 20261224-105425-d297, input 084bd77bf8, 225 words, prompt cache on.

| Mode | Tier | Seconds | Tokens written | Items extracted | Items verified | Items needing review | Quotes in final text | OK | Wrong speaker | Not found |
|---|---|---|---|---|---|---|---|---|---|---|
| email | quality | 145 | 2040 | - | - | - | 12 | 12 | 0 | 0 |
