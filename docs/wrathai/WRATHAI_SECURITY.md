# WrathAI security notes

| Area | State |
|---|---|
| Model integrity | Download and every load are checked against the SHA-256 pinned in `wrathai/models.json`; mismatch = refuse (download discarded). The pin was confirmed by CI downloading the real file (run 48963269338: `OK, SHA-256 matches`). The pin does not prove the model is *safe*, only that it is the file that was reviewed. |
| Runtime integrity | llama.cpp is built from a commit pinned in `.github/workflows/wrathai.yml` (checked with `git rev-parse`). There is no signed release of WrathAI yet. |
| Network exposure | Loopback only (CI-tested). |
| Local access control | **None.** llama-server runs without `--api-key`; another process or user on the same machine can send it requests while it runs. Acceptable for a single-user phone/PC session, not for a shared machine. |
| Prompt injection / unsafe output | Not addressed. WrathAI has no tools or agents, so a model reply can only print text; do not paste its output into a shell unread. |
| Resource exhaustion | `--ctx` and `--max-tokens` bound memory and time; no per-process memory limit is enforced. |
| Supply chain | Python stdlib only. llama.cpp and the model are third-party code/data (MIT / Apache-2.0). |

Report vulnerabilities privately through the repository's security policy (`.github/SECURITY.md`).
