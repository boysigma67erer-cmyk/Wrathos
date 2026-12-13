# SPDX-License-Identifier: GPL-2.0-or-later
"""Streaming chat client for llama-server's OpenAI-compatible API. Only ever talks to 127.0.0.1."""
import http.client
import json
import time

HOST = "127.0.0.1"


class ServerError(Exception):
    pass


def _target(x):
    """`x` is a bare port number (no authentication) or an object with .port and .api_key (a runtime.Server)."""
    if isinstance(x, int):
        return x, None
    return x.port, getattr(x, "api_key", None)


def _conn(port, timeout):
    return http.client.HTTPConnection(HOST, port, timeout=timeout)


def _headers(key, **extra):
    h = {"Content-Type": "application/json"}
    h.update(extra)
    if key:
        h["Authorization"] = "Bearer " + key
    return h


def count_tokens(port, text, timeout=30):
    """Exact token count from the loaded model's own tokenizer (POST /tokenize)."""
    port, key = _target(port)
    c = _conn(port, timeout)
    c.request("POST", "/tokenize", json.dumps({"content": text}), _headers(key))
    r = c.getresponse()
    body = r.read()
    c.close()
    if r.status != 200:
        raise ServerError(f"/tokenize -> HTTP {r.status}: {body[:200]!r}")
    return len(json.loads(body)["tokens"])


def stream_chat(port, messages, stats, *, max_tokens=512, temperature=0.7, top_p=0.8, top_k=20, seed=None,
                thinking=False, cache_prompt=None, timeout=600):
    """Generator of (kind, text) with kind in {"content", "reasoning"}. `stats` (a dict) is filled in as it runs:
    ttft_s, total_s, content_chunks, completion_tokens, prompt_tokens, tokens_per_s (decode), prompt_tokens_per_s,
    finish_reason, chunk_times (monotonic offsets of every streamed chunk)."""
    body = {"model": "wrath", "messages": messages, "stream": True, "max_tokens": max_tokens,
            "temperature": temperature, "top_p": top_p, "top_k": top_k,
            "stream_options": {"include_usage": True}, "chat_template_kwargs": {"enable_thinking": bool(thinking)}}
    if seed is not None:
        body["seed"] = seed
    if cache_prompt is not None:
        body["cache_prompt"] = bool(cache_prompt)      # False: reprocess the whole prompt (honest prefill timing)
    stats.update(ttft_s=None, total_s=None, content_chunks=0, completion_tokens=None, prompt_tokens=None,
                 tokens_per_s=None, prompt_tokens_per_s=None, finish_reason=None, chunk_times=[])
    t0 = time.monotonic()
    port, key = _target(port)
    c = _conn(port, timeout)
    c.request("POST", "/v1/chat/completions", json.dumps(body), _headers(key, Accept="text/event-stream"))
    r = c.getresponse()
    if r.status != 200:
        detail = r.read(500)
        c.close()
        raise ServerError(f"HTTP {r.status}: {detail!r}")
    try:
        while True:
            line = r.readline()
            if not line:
                break
            line = line.strip()
            if not line.startswith(b"data:"):
                continue
            data = line[5:].strip()
            if data == b"[DONE]":
                break
            obj = json.loads(data)
            if obj.get("usage"):
                stats["completion_tokens"] = obj["usage"].get("completion_tokens")
                stats["prompt_tokens"] = obj["usage"].get("prompt_tokens")
            tm = obj.get("timings")
            if tm:
                stats["tokens_per_s"] = tm.get("predicted_per_second")
                stats["prompt_tokens_per_s"] = tm.get("prompt_per_second")
            for ch in obj.get("choices") or []:
                if ch.get("finish_reason"):
                    stats["finish_reason"] = ch["finish_reason"]
                d = ch.get("delta") or {}
                for kind, key in (("reasoning", "reasoning_content"), ("content", "content")):
                    txt = d.get(key)
                    if txt:
                        now = time.monotonic() - t0
                        if stats["ttft_s"] is None:
                            stats["ttft_s"] = now
                        stats["chunk_times"].append(round(now, 4))
                        if kind == "content":
                            stats["content_chunks"] += 1
                        yield kind, txt
    finally:
        c.close()
        stats["total_s"] = time.monotonic() - t0
        n = stats["completion_tokens"] or len(stats["chunk_times"])
        if stats["tokens_per_s"] is None and stats["ttft_s"] is not None and n > 1 and stats["total_s"] > stats["ttft_s"]:
            stats["tokens_per_s"] = (n - 1) / (stats["total_s"] - stats["ttft_s"])    # measured by us, from chunk timing
            stats["tokens_per_s_source"] = "wall-clock"
        elif stats["tokens_per_s"] is not None:
            stats["tokens_per_s_source"] = "server timings"
