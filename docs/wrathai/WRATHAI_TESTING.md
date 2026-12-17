# WrathAI testing

| Test | Command | What it proves | What it does NOT prove |
|---|---|---|---|
| Unit (45 tests) | `python3 -B -W error::ResourceWarning tests/wrathai/test_wrathai.py` | Manifest rules, SHA-256 verify/install (tamper, sidecar forgery), context trimming, process start/stop/fallback/timeouts, loopback binding, SSE parsing and statistics, CLI behavior, privacy source guard. Mutation-checked: deliberately breaking the hash check, the install check, the bind address and the trimming each made tests fail. | Anything about a real model. It uses `fake_llama_server.py`, a protocol double that only echoes text. |
| Real inference | `WRATHAI_LLAMA_SERVER=/path/llama-server python3 tests/wrathai/integration.py` (needs the model installed) | A real llama.cpp server runs the real model: non-empty relevant streamed answer (several chunks over time), token usage, decode speed, multi-turn recall of earlier facts, reset forgets, context window with the real tokenizer, server unreachable on the non-loopback address, RSS visible, process gone after stop. | Answer quality beyond these smoke checks; Android/Termux; any phone. (17 checks, including that a request without the session key gets HTTP 401 from the real server; passed on GitHub x86-64 and ARM64 runners, run `49063745259`.) |
| CI | `.github/workflows/wrathai.yml` (jobs `unit`, `inference`) | Runs both of the above plus `ask` and `bench` on a GitHub x86-64 runner, with llama.cpp built at the pinned commit. Every step is mandatory. | Phone behavior. |

A check that cannot run prints `SKIPPED` and is counted separately; it is never reported as passed.
The `INFO thinking=True` line in the integration test is an observation, not an assertion.
