# WrathAI architecture (0.1.0)

WrathAI is a local-first assistant. It does **not** contain a model or an inference engine of its own: it wraps the
open-source [llama.cpp](https://github.com/ggml-org/llama.cpp) `llama-server` (MIT) and an existing open-weight model,
and adds the parts around them: integrity checks, process control, streaming, a context window, resource monitoring,
benchmarks and a command-line interface. Python 3 standard library only, no third-party packages.

```
python3 -m wrathai  ->  cli.py
   models.py   registry (models.json), SHA-256 verification, verified download
   runtime.py  starts/stops llama-server, always --host 127.0.0.1, free port, health poll
   client.py   POST /v1/chat/completions (SSE streaming), /tokenize; fills timing statistics
   context.py  system prompt + as many recent exchanges as fit the window (model's own tokenizer)
   monitor.py  /proc and /sys readers + sampler thread (RSS, CPU, temperature, battery)
   bench.py    measured benchmark (load time, first token, decode/prefill speed, RAM, CPU)
```

Flow of `wrathai ask`: verify the model file against the SHA-256 pinned in `models.json` (refuse on mismatch) ->
start `llama-server` on `127.0.0.1:<free port>` -> wait for `/health` -> stream the answer token chunk by token chunk ->
stop the server. Nothing is sent anywhere but loopback.

## Decisions
- **Reuse llama.cpp** instead of writing an inference engine: it already supports many models, quantization and ARM64
  CPUs. Writing our own would be less capable and a maintenance burden (see `WRATHAI_FREEDOM_POLICY.md`).
- **Pinned everything**: llama.cpp by commit (`e43fe3b`, tag b13190), model by SHA-256. A manifest entry without a
  pinned hash or a recorded license source is refused at load time.
- **Server process, not a library binding**: keeps WrathAI dependency-free and makes the runtime replaceable.

## Not implemented (do not assume it exists)
Cloud providers (none, by design), model router/selection by task, vision, speech, embeddings/RAG, long-term memory,
tool use/agents, fine-tuning, any graphical interface or Android app, GPU/NPU acceleration, a WrathOS integration.
Only one model is registered. Tested only on x86-64 Linux (CI); ARM64 and Android are unverified.
