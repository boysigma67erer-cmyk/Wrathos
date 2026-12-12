# WrathAI performance (measured, one machine type only)

**These are GitHub-runner numbers, not phone numbers.** No measurement exists for ARM64 or any phone.

Machine (printed by the benchmark in CI): x86-64, 4 vCPU (`avx2`, `avx512f`, `fma`), 15.7 GB RAM, Linux, Python 3.12.
Runtime: llama.cpp commit `e43fe3b` built **portable** (`-DGGML_NATIVE=OFF`), CPU only, 4 threads, context 4096.
Model: Qwen3-1.7B Q4_K_M (1,282,439,264 bytes). Greedy decoding, 96-token limit, short prompts (26-32 tokens), prompt cache disabled.

## Run `48964156738` (commit `614ae57`; `python3 -m wrathai bench --runs 3`)
| Metric | Result |
|---|---|
| Model load (server ready) | 1.41 s (file was already in the OS page cache after hash verification; a cold load from phone storage will be slower and is unmeasured) |
| Time to first token | 0.379 / 0.410 / 0.383 s (median 0.383 s) |
| Decode speed | 29.0 / 28.8 / 28.5 tokens/s (median 28.8) |
| Prompt (prefill) speed | 69.1 / 79.8 / 70.1 tokens/s (median 70.1; only 26-32 prompt tokens, so not representative of long prompts) |
| Peak server RAM (RSS) | 2408.5 MB at context 4096 (includes the memory-mapped model) |
| CPU use of the server | 397% average (about 4 cores busy) |
| Temperature, battery | not available on the runner |

## Variance warning
The earlier run `48963269338` (commit `793e255`) measured decode at 18.4-20.1 tokens/s (median 18.9) on what should be the same
runner type, versus 28.8 above: **about 50% difference between runs.** Shared cloud runners are noisy; treat any single figure
as indicative only. That earlier run also reused the prompt cache in its third benchmark pass (time to first token 0.06 s),
a flaw in the benchmark that was fixed (`cache_prompt=false`); its prompt-speed and first-token medians are not valid.

## Not measured
ARM64 / phone speed, cold-start load time, long-prompt prefill, memory at larger contexts, battery and thermal behavior,
other quantizations or models. Do not extrapolate these figures to a phone.
