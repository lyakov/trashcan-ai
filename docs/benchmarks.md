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

### Time to first token: 2026-12-19 05:24, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ~4k-token prompt, non-streaming, via http://127.0.0.1:8080

| Tier | Prompt tokens | Prompt time (s) | Prompt tok/s | Gen tok/s |
|---|---|---|---|---|

### Time to first token: 2026-12-19 05:24, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ~4k-token prompt, non-streaming, via http://127.0.0.1:8080

| Tier | Prompt tokens | Prompt time (s) | Prompt tok/s | Gen tok/s |
|---|---|---|---|---|

### Time to first token: 2026-12-19 05:28, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ~4k-token prompt, non-streaming, via http://127.0.0.1:8080

| Tier | Prompt tokens | Prompt time (s) | Prompt tok/s | Gen tok/s |
|---|---|---|---|---|

### Time to first token: 2026-12-19 05:28, llama.cpp b13120, kernel 7.3.8-4-omarchy

Settings: ~4k-token prompt, non-streaming, via http://127.0.0.1:8080

| Tier | Prompt tokens | Prompt time (s) | Prompt tok/s | Gen tok/s |
|---|---|---|---|---|
| code | 4 | 0.1 | 21 | 18.1 |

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
