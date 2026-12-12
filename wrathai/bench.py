# SPDX-License-Identifier: GPL-2.0-or-later
"""Measured benchmark: model load time, time to first token, decode/prefill speed, RAM, CPU, temperature, battery."""
import json
import statistics
import subprocess
import time

from . import __version__, client, monitor

PROMPTS = [
    "Explain in three sentences what a kernel does in an operating system.",
    "Write a short C function that reverses a string in place, then explain it in two sentences.",
]


def runtime_version(binary):
    try:
        r = subprocess.run([binary, "--version"], capture_output=True, text=True, timeout=20)
        return " | ".join((r.stdout + r.stderr).strip().splitlines()[:3])
    except (OSError, subprocess.SubprocessError):
        return None


def median(xs):
    xs = [x for x in xs if x is not None]
    return round(statistics.median(xs), 3) if xs else None


def run(server, model, runs=3, max_tokens=96, prompts=PROMPTS):
    sampler = monitor.Sampler(server.pid)
    sampler.start()
    results = []
    for i in range(runs):
        stats = {}
        text = "".join(t for k, t in client.stream_chat(
            server.port, [{"role": "user", "content": prompts[i % len(prompts)]}], stats,
            max_tokens=max_tokens, temperature=0.0, top_k=1, seed=1, thinking=False, cache_prompt=False) if k == "content")
        n = stats["completion_tokens"] or len(stats["chunk_times"])
        results.append({"run": i + 1, "ttft_s": stats["ttft_s"], "total_s": stats["total_s"], "tokens": n,
                        "tokens_per_s": stats["tokens_per_s"], "tokens_per_s_source": stats.get("tokens_per_s_source"),
                        "prompt_tokens": stats["prompt_tokens"], "prompt_tokens_per_s": stats["prompt_tokens_per_s"],
                        "chars": len(text)})
    res = sampler.stop()
    return {
        "wrathai": __version__, "model": model.id, "model_sha256": model.sha256, "quant": model.quant,
        "runtime": runtime_version(server.binary), "ctx": server.ctx, "threads": server.threads,
        "device": monitor.device_info(), "model_load_s": round(server.load_seconds, 2) if server.load_seconds else None,
        "runs": results,
        "summary": {"ttft_s_median": median([r["ttft_s"] for r in results]), "tokens_per_s_median": median([r["tokens_per_s"] for r in results]),
                    "prompt_tokens_per_s_median": median([r["prompt_tokens_per_s"] for r in results]),
                    "total_s_median": median([r["total_s"] for r in results]), **res},
        "measured_at_unix": int(time.time()),
        "note": "Numbers describe THIS machine only. Numbers from a CI runner are not phone numbers.",
    }


def pretty(b):
    s = b["summary"]
    return (f"model {b['model']} ({b['quant']}), ctx {b['ctx']}, {b['threads']} threads, load {b['model_load_s']} s\n"
            f"  time to first token (median): {s['ttft_s_median']} s\n"
            f"  decode speed (median):        {s['tokens_per_s_median']} tokens/s\n"
            f"  prompt speed (median):        {s['prompt_tokens_per_s_median']} tokens/s\n"
            f"  peak RAM (server):            {s['peak_rss_mb']} MB, CPU avg {s['cpu_pct_avg']}%\n"
            f"  max temperature: {s['max_temp_c']} C, battery {s['battery_start']} -> {s['battery_end']}")


def dump(b, path):
    with open(path, "w") as f:
        json.dump(b, f, indent=2)
