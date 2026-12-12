# SPDX-License-Identifier: GPL-2.0-or-later
"""python3 -m wrathai  models | doctor | ask | chat | bench"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

from . import __version__, bench, client, context, models, monitor, runtime

SYSTEM = "You are WrathAI, a helpful assistant running locally on the user's own device. Be accurate and concise; say so when you are unsure."


def _progress(done, total):
    if total:
        sys.stderr.write(f"\r  {done / 1048576:.0f}/{total / 1048576:.0f} MB ({100 * done // total}%)")
    else:
        sys.stderr.write(f"\r  {done / 1048576:.0f} MB")
    sys.stderr.flush()


def cmd_models(a):
    ms = models.load_manifest()
    if a.action == "list":
        for m in ms:
            p = models.path_of(m)
            state = "installed" if p.is_file() else "not installed"
            print(f"{m.id:24} {m.name:28} {state:14} license {m.license}  min RAM ~{m.min_ram_mb} MB")
        print(f"models directory: {models.models_dir()}")
        return 0
    m = models.get(a.id)
    if a.action == "info":
        print(json.dumps(m.__dict__, indent=2))
        return 0
    if a.action == "verify":
        ok = models.verify(m, progress=_progress)
        sys.stderr.write("\n")
        size = f", {models.path_of(m).stat().st_size} bytes" if models.path_of(m).is_file() else ""
        print(f"{m.id}: {'OK, SHA-256 matches the pinned hash' if ok else 'NOT VERIFIED (missing or hash mismatch)'}{size}")
        return 0 if ok else 1
    if a.action == "install":
        if models.path_of(m).is_file() and models.verify(m):
            print(f"already installed and verified: {models.path_of(m)}")
            return 0
        issues = models.compat_issues(m, monitor.mem_available_mb(), os.uname().machine)
        for i in issues:
            print(f"warning: {i}", file=sys.stderr)
        if not a.yes:
            print(f"This downloads {m.file} (about {m.size_bytes // 1048576 if m.size_bytes else '1300'} MB) from\n  {m.url}\nand verifies SHA-256 {m.sha256}.\nIt is the only network access WrathAI makes. Continue? [y/N] ", end="", flush=True)
            if sys.stdin.readline().strip().lower() not in ("y", "yes"):
                return 1
        try:
            p = models.install(m, progress=_progress)
        except models.IntegrityError as e:
            print(f"\nERROR: {e}", file=sys.stderr)
            return 2
        sys.stderr.write("\n")
        print(f"installed and verified: {p}")
        return 0
    if a.action == "remove":
        p = models.path_of(m)
        for f in (p, p.with_name(p.name + ".verified.json")):
            f.unlink(missing_ok=True)
        print(f"removed {p}")
        return 0


def cmd_doctor(a):
    info = monitor.device_info(str(models.models_dir()) if models.models_dir().exists() else ".")
    out = {"device": info, "runtime": None, "models": []}
    try:
        out["runtime"] = runtime.find_server(a.server)
    except runtime.RuntimeError_ as e:
        out["runtime_error"] = str(e)
    for m in models.load_manifest():
        out["models"].append({"id": m.id, "installed": models.path_of(m).is_file(),
                              "issues": models.compat_issues(m, info["mem_available_mb"], info["arch"])})
    if a.json:
        print(json.dumps(out, indent=2))
    else:
        d = info
        print(f"WrathAI {__version__}\n  CPU {d['arch']} x{d['cores']}  features: {' '.join(d['cpu_features']) or 'none detected'}")
        print(f"  RAM {d['mem_available_mb']} MB available of {d['mem_total_mb']} MB; disk free {d['disk_free_mb']} MB")
        print(f"  temperature {d['thermal_max_c']} C; battery {d['battery']}")
        print(f"  runtime: {out['runtime'] or 'NOT FOUND - ' + out.get('runtime_error', '')}")
        for m in out["models"]:
            print(f"  model {m['id']}: {'installed' if m['installed'] else 'not installed'}; " + ("fits" if not m["issues"] else "; ".join(m["issues"])))
        print("  network: WrathAI listens/connects only on 127.0.0.1; the sole outside access is `models install` (explicit, hash-verified). No cloud provider is implemented.")
    return 0


def _start(a):
    m = models.get(a.model)
    p = models.path_of(m)
    if not p.is_file():
        raise SystemExit(f"model not installed: python3 -m wrathai models install {m.id}")
    sys.stderr.write("verifying model integrity (SHA-256)...\n")
    if not models.verify(m, progress=_progress):
        raise SystemExit(f"\nREFUSING to load {p}: SHA-256 does not match the pinned hash")
    sys.stderr.write("\n")
    binary = runtime.find_server(a.server)
    log = models.home() / "llama-server.log"
    models.home().mkdir(parents=True, exist_ok=True)
    sys.stderr.write(f"loading {m.id} (ctx {a.ctx or m.ctx_default})...\n")
    srv = runtime.Server(binary, p, ctx=a.ctx or m.ctx_default, threads=a.threads, log_path=log).start()
    sys.stderr.write(f"ready in {srv.load_seconds:.1f} s (server log: {log})\n")
    return m, srv


def _generate(srv, m, conv, a):
    stats = {}
    out = []
    think = bool(getattr(a, "think", False)) and m.thinking
    for kind, text in client.stream_chat(srv.port, conv.messages(), stats, max_tokens=a.max_tokens, temperature=a.temperature, thinking=think):
        if kind == "content":
            out.append(text)
            sys.stdout.write(text)
        else:
            sys.stdout.write("\x1b[2m" + text + "\x1b[0m")
        sys.stdout.flush()
    sys.stdout.write("\n")
    return "".join(out), stats


def _stat_line(s):
    f = lambda v, p=2: "?" if v is None else f"{v:.{p}f}"
    return (f"[first token {f(s['ttft_s'])} s | {f(s['tokens_per_s'], 1)} tokens/s ({s.get('tokens_per_s_source', '?')}) | "
            f"{s['completion_tokens'] or len(s['chunk_times'])} tokens | {f(s['total_s'], 1)} s total]")


def cmd_ask(a):
    m, srv = _start(a)
    with srv:
        conv = context.Conversation(SYSTEM, srv.ctx, lambda t: client.count_tokens(srv.port, t))
        conv.add_user(a.prompt)
        _, s = _generate(srv, m, conv, a)
        print(_stat_line(s), file=sys.stderr)
    return 0


def cmd_chat(a):
    m, srv = _start(a)
    with srv:
        conv = context.Conversation(SYSTEM, srv.ctx, lambda t: client.count_tokens(srv.port, t))
        print("WrathAI chat (local model, nothing leaves this device). /reset  /think on|off  /stats  /quit")
        last = None
        while True:
            try:
                line = input("\nyou> ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if not line:
                continue
            if line == "/quit":
                break
            if line == "/reset":
                conv.reset()
                print("context cleared")
                continue
            if line == "/stats":
                print(f"context: {conv.used()} of {srv.ctx} tokens used, {conv.dropped_turns} old turns dropped; last: {_stat_line(last) if last else 'n/a'}")
                continue
            if line.startswith("/think"):
                a.think = line.endswith("on")
                print(f"reasoning {'on' if a.think else 'off'}" + ("" if m.thinking else " (this model has no reasoning mode)"))
                continue
            before = conv.dropped_turns
            try:
                conv.add_user(line)
            except context.ContextOverflow as e:
                print(f"error: {e}")
                continue
            if conv.dropped_turns > before:
                print(f"(context full: dropped {conv.dropped_turns - before} oldest message(s))")
            try:
                reply, last = _generate(srv, m, conv, a)
            except KeyboardInterrupt:
                print("\n(interrupted)")
                conv.turns.pop()
                continue
            conv.add_assistant(reply)
            print(_stat_line(last))
    return 0


def cmd_bench(a):
    m, srv = _start(a)
    with srv:
        b = bench.run(srv, m, runs=a.runs, max_tokens=a.max_tokens)
    print(bench.pretty(b))
    if a.out:
        bench.dump(b, a.out)
        print(f"saved {a.out}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="wrathai", description="WrathAI: local-first AI assistant (real inference via llama.cpp, no mock mode)")
    ap.add_argument("--version", action="version", version=__version__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    pm = sub.add_parser("models", help="list/info/verify/install/remove models")
    pm.add_argument("action", choices=["list", "info", "verify", "install", "remove"])
    pm.add_argument("id", nargs="?")
    pm.add_argument("--yes", action="store_true", help="do not ask before downloading")
    pm.set_defaults(fn=cmd_models)
    pd = sub.add_parser("doctor", help="device capabilities, runtime and model compatibility")
    pd.add_argument("--json", action="store_true")
    pd.add_argument("--server")
    pd.set_defaults(fn=cmd_doctor)
    for name, fn, extra in (("ask", cmd_ask, True), ("chat", cmd_chat, False), ("bench", cmd_bench, False)):
        p = sub.add_parser(name)
        if extra:
            p.add_argument("prompt")
        p.add_argument("--model", default=models.load_manifest()[0].id)
        p.add_argument("--server")
        p.add_argument("--ctx", type=int)
        p.add_argument("--threads", type=int)
        p.add_argument("--max-tokens", type=int, default=512 if name != "bench" else 96, dest="max_tokens")
        p.add_argument("--temperature", type=float, default=0.7)
        p.add_argument("--think", action="store_true", help="enable the model's reasoning mode if it has one")
        if name == "bench":
            p.add_argument("--runs", type=int, default=3)
            p.add_argument("--out")
        p.set_defaults(fn=fn)
    a = ap.parse_args(argv)
    if a.cmd == "models" and a.action != "list" and not a.id:
        ap.error(f"models {a.action} needs a model id")
    try:
        return a.fn(a)
    except (runtime.RuntimeError_, client.ServerError, context.ContextOverflow, models.IntegrityError, KeyError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
