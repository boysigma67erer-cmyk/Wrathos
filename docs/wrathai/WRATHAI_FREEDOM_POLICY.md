# WrathAI freedom policy

1. **Local by default, local always for now.** No cloud provider exists. If one is ever added it must be opt-in per
   request, clearly labeled "NOT LOCAL" in the interface, and never used as a silent fallback.
2. **Open software.** WrathAI is GPL-2.0-or-later (see `NOTICE.md`); the runtime (llama.cpp, MIT) and the registered models
   (open weights under licenses checked on their model cards) are third-party and keep their own licenses.
3. **No lock-in.** Models are ordinary GGUF files; the runtime is a replaceable `llama-server`; your data stays on your device.
4. **No telemetry, no accounts, no hidden network calls.** The one download path is explicit and hash-verified.
5. **No fake features.** Tests that cannot run are reported as skipped; benchmark numbers say which machine they came from.
6. **No model training from scratch.** Existing open-weight models are integrated; fine-tuning would come later and only if
   evaluations show a need.
7. **No automatic device changes.** WrathAI never flashes, unlocks or modifies a device.
