# WrathAI security notes

| Area | State |
|---|---|
| Model integrity | Download and every load are checked against the SHA-256 pinned in `wrathai/models.json`; mismatch = refuse (download discarded). The pin was confirmed by CI downloading the real file (run 48963269338: `OK, SHA-256 matches`). The pin does not prove the model is *safe*, only that it is the file that was reviewed. |
| Runtime integrity | llama.cpp is built from a commit pinned in `.github/workflows/wrathai.yml` (checked with `git rev-parse`). There is no signed release of WrathAI yet. |
| Network exposure | Loopback only (CI-tested). |
| Local access control | llama-server always starts with `--api-key-file`: a random per-session key (`secrets.token_urlsafe(32)`) in a 0600 file inside a 0700 temporary directory, removed when the server stops; the key is never on the command line. Requests without the key get HTTP 401 (CI run `49063745259`, real llama-server, both runners). `/health` stays public (loopback only). **Limit:** a process running as the *same user* can read the key file, so this does not protect against code already running as you; it stops other users and unauthenticated local clients. |
| Prompt injection / unsafe output | Not addressed. WrathAI has no tools or agents, so a model reply can only print text; do not paste its output into a shell unread. |
| Resource exhaustion | `--ctx` and `--max-tokens` bound memory and time; no per-process memory limit is enforced. |
| Supply chain | Python stdlib only. llama.cpp and the model are third-party code/data (MIT / Apache-2.0). |

Report vulnerabilities privately through the repository's security policy (`.github/SECURITY.md`).
