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
