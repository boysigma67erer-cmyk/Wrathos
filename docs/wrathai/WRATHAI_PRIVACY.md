# WrathAI privacy

**Network behavior (verified by code and tests)**
- The model runs locally. `llama-server` is started with `--host 127.0.0.1`; CI checks that it does **not** answer on the
  machine's own non-loopback address (`tests/wrathai/integration.py`, check "server is unreachable ...").
- The only outbound connection WrathAI makes is `python3 -m wrathai models install <id>`: one HTTPS download of the model
  file from the URL in `models.json` (Hugging Face), after you confirm (or pass `--yes`). The request reveals your IP
  address and the User-Agent `wrathai/0.1` to that host. The file is accepted only if its SHA-256 matches the pinned hash.
- No telemetry, analytics, crash reporting or update checks exist. A unit test scans the package source and fails if
  it finds the names of common HTTP libraries, cloud API hosts or telemetry words, or if `urlopen` appears outside `models.py`
  (a guard against accidents, not a proof: it cannot catch every way to open a socket).
- No cloud provider is implemented, so nothing can be silently sent to one.

**Data on disk**
- Conversations live in memory only; nothing is written when you quit. (No history feature exists yet.)
- `WRATHAI_HOME` (default `~/.local/share/wrathai`) holds the model, a small `*.verified.json` cache of the hash check,
  and `llama-server.log`. The server log is written by llama.cpp; **it has not been audited for whether it records
  prompt text** — treat it as potentially sensitive.

**Local exposure**
- While running, the llama-server port is loopback-only and requires a per-session key; a process running as the same user can still read that key (see `WRATHAI_SECURITY.md`).
