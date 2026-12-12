# WrathAI models

A model is registered only with: a pinned SHA-256, an `https` URL, and a **license that was read on the model card**
(`license_source` records where and when). "Weights are downloadable" is not the same as "open source".

## Registered
| id | model | file | license | verified how |
|---|---|---|---|---|
| `qwen3-1.7b-q4_k_m` | Qwen3 1.7B, Q4_K_M GGUF (converted by ggml-org) | `Qwen3-1.7B-Q4_K_M.gguf`, about 1.28 GB per the Hugging Face file page | Apache-2.0 | Hugging Face model cards `Qwen/Qwen3-1.7B-GGUF` and `ggml-org/Qwen3-1.7B-GGUF` both state apache-2.0 (read 2026-12-12). SHA-256 confirmed by CI downloading the file. Real inference confirmed in CI (`WRATHAI_TESTING.md`). |

## Candidates (NOT registered, NOT verified)
Written from memory; **each license must be read on its model card before adding**, and some families have
custom terms (for example Llama and Gemma licenses are not OSI open-source licenses). Do not add a model until it has
a pinned hash, a verified license, and a CI inference run.
- Other Qwen3 sizes (0.6B for weak phones, 4B/8B for strong ones) - same family, license to be re-read per card.
- SmolLM2 / Phi-family small models - candidates for 1-4B; licenses to be checked.
- A code-specialized model, a vision model, speech (Whisper-class) and an embedding model - roles in the WrathAI
  directive; none started.

Roles other than "general" do not exist yet, and there is no model router.
