# WrathAI roadmap

**Done (0.1.0, CI-verified):** local prototype with real inference (llama.cpp + Qwen3-1.7B Q4_K_M), streaming CLI, model
registry with pinned hashes and license records, context window, resource monitoring, measured benchmark, privacy and
integrity tests.

**Next**
- P1: first run on a real ARM64 phone (Termux) and an ARM64 CI runner; record the result honestly in `docs/DEVICE_COMPATIBILITY.md`.
- P1: resumable downloads. (Authentication on the local port: done, CI-verified.)
- P2: saved conversations (encrypted, opt-in); small second model (0.6B) for weak devices; evaluation set (`WRATHAI_MODEL_EVALUATION.md`).
- P3: model manager with per-device recommendations; embeddings + local retrieval; speech; vision; an original mobile interface;
  integration with WrathOS images. None of these exist yet.
