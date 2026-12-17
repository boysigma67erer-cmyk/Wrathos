# WrathAI known issues and limits (0.1.0)

1. **Only GitHub runners have run it:** x86-64 and ARM64 (Neoverse-class, 4 cores) Linux. Android/Termux is untested; no phone has run WrathAI.
2. **Reasoning mode eats tokens.** With `--think` and a 200-token limit, the model produced 480 characters of reasoning and
   no answer (CI observation, finish reason `length`). Use a larger `--max-tokens` with `--think`.
3. **Local access control is per-session-key only.** A process running as the same user can read the key file (`WRATHAI_SECURITY.md`).
4. **No saved history, no long-term memory.** Context management drops the oldest whole exchanges; it does not summarize.
5. **One model, one role.** No router, vision, speech, embeddings, code model or tool use.
6. **Answer quality is not evaluated** (`WRATHAI_MODEL_EVALUATION.md`). A 1.7B model will make factual mistakes; that is
   expected, not measured.
7. **Downloads do not resume.** An interrupted `models install` restarts from zero (the `.part` file is overwritten).
8. The free-disk check before a download uses the recorded size (1,282,439,264 bytes) plus 5%; it does not account for other writers filling the disk during the download.
9. **Per-message token overhead is an estimate** (8 tokens) in the context window; the reply reserve (512 tokens) absorbs the error.
10. **llama-server's own log may contain request details;** it has not been audited (`WRATHAI_PRIVACY.md`).
11. **CPU only**, no GPU/NPU acceleration; speed on phones is unknown.
12. **Model license summaries are the project's reading of model cards, not legal advice.**
13. The unit tests' `fake_llama_server.py` is a protocol double. It proves nothing about models.
