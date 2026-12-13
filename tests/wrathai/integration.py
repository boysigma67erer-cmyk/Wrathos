#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""REAL-INFERENCE integration test: a real llama.cpp `llama-server` runs a real, hash-verified GGUF model.
No fake server, no canned replies. Needs WRATHAI_LLAMA_SERVER (or llama-server on PATH) and the model installed
(`python3 -m wrathai models install qwen3-1.7b-q4_k_m --yes`). Every check prints PASS/FAIL with its evidence; a
check that cannot run prints SKIPPED and is counted, never reported as passed. Exit status 1 on any failure."""
import json
import os
import socket
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from wrathai import bench, client, context, models, monitor, runtime   # noqa: E402

passed, failed, skipped = [], [], []


def check(name, ok, evidence=""):
    (passed if ok else failed).append(name)
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"   [{evidence}]" if evidence else ""), flush=True)
    return ok


def skip(name, why):
    skipped.append(name)
    print(f"  SKIPPED  {name}   [{why}]", flush=True)


def reply(srv, messages, **kw):
    stats = {}
    parts = {"content": [], "reasoning": []}
    for kind, t in client.stream_chat(srv, messages, stats, **kw):
        parts[kind].append(t)
    return "".join(parts["content"]), "".join(parts["reasoning"]), stats


def main():
    m = models.get(sys.argv[1] if len(sys.argv) > 1 else models.load_manifest()[0].id)
    check("model file present and SHA-256 equals the pinned hash", models.verify(m), m.file)
    if failed:
        return finish()
    binary = runtime.find_server()
    print(f"runtime: {bench.runtime_version(binary)}")
    print(f"device: {monitor.device_info()}")
    log = Path(os.environ.get("WRATHAI_HOME", ".")) / "integration-llama-server.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    srv = runtime.Server(binary, models.path_of(m), ctx=4096, log_path=log)
    try:
        srv.start(timeout=600)
    except runtime.RuntimeError_ as e:
        check("llama-server loads the model and reports healthy", False, str(e)[:800])
        return finish()
    try:
        check("llama-server loads the model and reports healthy", srv.health() == 200,
              f"load {srv.load_seconds:.1f}s, threads {srv.threads}, optional flags kept: {srv.used_optional}")

        # --- tokenizer of the loaded model ---
        a, b = client.count_tokens(srv, "Hello world"), client.count_tokens(srv, "Hello world " * 50)
        check("model tokenizer gives sane counts", 0 < a < b, f"'Hello world'={a}, x50={b}")

        # --- authentication of the local server (real llama-server) ---
        import http.client
        c = http.client.HTTPConnection("127.0.0.1", srv.port, timeout=10)
        c.request("POST", "/v1/chat/completions", json.dumps({"messages": [{"role": "user", "content": "hi"}], "max_tokens": 1}), {"Content-Type": "application/json"})
        code_nokey = c.getresponse().status; c.close()
        check("a request WITHOUT the session key is rejected by the real server", code_nokey in (401, 403), f"HTTP {code_nokey}")
        key_ok = oct(os.stat(srv.key_file).st_mode & 0o777) == "0o600" and srv.api_key not in " ".join(srv.proc.args)
        check("the key is in a 0600 file and not on the command line", key_ok)

        # --- real streamed generation ---
        text, reasoning, st = reply(srv, [{"role": "user", "content": "Count from one to five, written as words, separated by commas."}],
                                    max_tokens=64, temperature=0.0, top_k=1, seed=1, thinking=False)
        print(f"    model said: {text!r}")
        ct = st["chunk_times"]
        check("answer is non-empty text", len(text.strip()) > 0, f"{len(text)} chars")
        check("answer is streamed incrementally (many chunks spread over time)",
              st["content_chunks"] >= 3 and ct[-1] - ct[0] > 0.05, f"{st['content_chunks']} chunks over {ct[-1] - ct[0]:.2f}s" if ct else "no chunks")
        check("answer is relevant (mentions the numbers asked for)", any(w in text.lower() for w in ("one", "1")) and any(w in text.lower() for w in ("five", "5")), text[:80])
        check("thinking=False produces no reasoning stream", reasoning == "", f"{len(reasoning)} chars")
        check("server reports token usage and a finish reason", bool(st["completion_tokens"]) and st["finish_reason"] in ("stop", "length"),
              f"prompt {st['prompt_tokens']}, completion {st['completion_tokens']}, finish {st['finish_reason']}")
        check("a decode speed was measured", bool(st["tokens_per_s"]) and st["tokens_per_s"] > 0,
              f"{st['tokens_per_s']} tokens/s ({st.get('tokens_per_s_source')}); first token {st['ttft_s']:.2f}s")

        # --- multi-turn memory through the real context window ---
        conv = context.Conversation("You are a concise assistant.", srv.ctx, lambda t: client.count_tokens(srv, t))
        conv.add_user("My name is Zorblax and my favourite colour is teal. Just say OK.")
        r1, _, _ = reply(srv, conv.messages(), max_tokens=32, temperature=0.0, top_k=1, seed=1)
        conv.add_assistant(r1)
        conv.add_user("What is my name and my favourite colour?")
        r2, _, _ = reply(srv, conv.messages(), max_tokens=48, temperature=0.0, top_k=1, seed=1)
        print(f"    turn 1: {r1!r}\n    turn 2: {r2!r}")
        check("conversation memory: the model recalls facts from an earlier turn", "zorblax" in r2.lower() and "teal" in r2.lower(), r2[:100])
        conv.reset()
        conv.add_user("What is my name?")
        r3, _, _ = reply(srv, conv.messages(), max_tokens=48, temperature=0.0, top_k=1, seed=1)
        print(f"    after /reset: {r3!r}")
        check("after reset the earlier name is really gone from context", "zorblax" not in r3.lower(), r3[:100])

        # --- context window management with the real tokenizer ---
        small = context.Conversation("sys", 300, lambda t: client.count_tokens(srv, t), reserve_tokens=64)
        for i in range(12):
            small.add_user(f"Question {i}: tell me something about the number {i} and what makes it interesting to people.")
            small.add_assistant(f"Answer {i}: {i} is a number that appears in many places.")
        check("context window drops old turns and stays within budget", small.dropped_turns > 0 and small.used() <= 300 - 64,
              f"dropped {small.dropped_turns}, used {small.used()} of {300 - 64}")

        # --- reasoning mode (observed, not asserted: depends on the model's chat template) ---
        rtext, rreason, rst = reply(srv, [{"role": "user", "content": "What is 17 times 3?"}], max_tokens=200, temperature=0.0, top_k=1, seed=1, thinking=True)
        print(f"    INFO thinking=True: {len(rreason)} reasoning chars, {len(rtext)} answer chars, finish {rst['finish_reason']}")

        # --- privacy: the server must not answer on a non-loopback address ---
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.connect(("192.0.2.1", 9)); ip = s.getsockname()[0]; s.close()
        except OSError:
            ip = None
        if not ip or ip.startswith("127."):
            skip("server is unreachable on the machine's own non-loopback address", "no non-loopback address on this machine")
        else:
            try:
                c = socket.create_connection((ip, srv.port), timeout=3); c.close(); reachable = True
            except OSError:
                reachable = False
            check("server is unreachable on the machine's own non-loopback address", not reachable, f"tried {ip}:{srv.port}")
            c = socket.create_connection(("127.0.0.1", srv.port), timeout=3); c.close()

        # --- resource monitoring on the live server ---
        rss = monitor.rss_mb(srv.pid)
        check("resource monitor sees the model's memory use", rss is not None and rss > 500, f"server RSS {rss:.0f} MB")
        pid = srv.pid
    finally:
        srv.stop()
    try:
        os.kill(pid, 0); gone = False
    except ProcessLookupError:
        gone = True
    check("llama-server process is gone after stop", gone)
    return finish()


def finish():
    print(f"\n{len(passed)} passed, {len(failed)} failed, {len(skipped)} skipped")
    print("INTEGRATION PASS" if not failed else "INTEGRATION FAIL: " + "; ".join(failed))
    return 0 if not failed else 1


if __name__ == "__main__":
    t0 = time.time()
    rc = main()
    print(f"({time.time() - t0:.0f}s)")
    sys.exit(rc)
