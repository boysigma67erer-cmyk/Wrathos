#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""PROTOCOL TEST DOUBLE - NOT AN AI MODEL AND NOT AN INFERENCE ENGINE.

Speaks just enough of llama-server's HTTP API (/health, /tokenize, /v1/chat/completions as SSE) for the unit tests
to exercise WrathAI's process management, SSE parsing, statistics and error handling without a 1 GB model. It never
produces "answers" other than a canned echo of the last user message. Nothing here may be cited as evidence that
WrathAI runs a model: that is shown only by tests/wrathai/integration.py against a real llama-server.

Environment knobs: FAKE_REJECT_JINJA=1 (exit like an old llama.cpp that rejects --jinja), FAKE_DIE=1 (exit at once),
FAKE_HTTP500=1 (answer chat requests with HTTP 500), FAKE_SLOW=<seconds> (delay before health turns ready), FAKE_CAPTURE=<file> (append each chat request body).
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path == "/health":
            if time.monotonic() < self.server.ready_at:
                return self._send(503, {"error": "loading"})
            return self._send(200, {"status": "ok"})
        self._send(404, {})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n) or b"{}")
        if self.server.api_key and self.headers.get("Authorization") != "Bearer " + self.server.api_key:
            return self._send(401, {"error": {"message": "Invalid API Key", "type": "authentication_error"}})
        if self.path == "/tokenize":
            return self._send(200, {"tokens": list(range(len(body.get("content", "").split())))})
        if self.path == "/v1/chat/completions":
            if os.environ.get("FAKE_HTTP500"):
                return self._send(500, {"error": "boom"})
            if os.environ.get("FAKE_CAPTURE"):
                with open(os.environ["FAKE_CAPTURE"], "a") as cap:
                    cap.write(json.dumps(body) + "\n")
            last = [m for m in body["messages"] if m["role"] == "user"][-1]["content"]
            words = ("echo: " + last).split()
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Connection", "close")
            self.end_headers()
            self.close_connection = True
            for i, w in enumerate(words):
                chunk = {"choices": [{"index": 0, "delta": {"content": (" " if i else "") + w}, "finish_reason": None}]}
                self.wfile.write(b"data: " + json.dumps(chunk).encode() + b"\n\n")
                self.wfile.flush()
                time.sleep(0.01)
            fin = {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}
            self.wfile.write(b"data: " + json.dumps(fin).encode() + b"\n\n")
            use = {"choices": [], "usage": {"prompt_tokens": 7, "completion_tokens": len(words)},
                   "timings": {"predicted_per_second": 123.5, "prompt_per_second": 456.5}}
            self.wfile.write(b"data: " + json.dumps(use).encode() + b"\n\n")
            self.wfile.write(b"data: [DONE]\n\n")
            self.wfile.flush()
            return
        self._send(404, {})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-m")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("-c", type=int)
    ap.add_argument("-t", type=int)
    ap.add_argument("--jinja", action="store_true")
    ap.add_argument("--api-key-file")
    if os.environ.get("FAKE_REJECT_JINJA") and "--jinja" in sys.argv:
        print("error: invalid argument: --jinja", file=sys.stderr)
        sys.exit(1)
    if os.environ.get("FAKE_DIE"):
        print("error: failed to load model", file=sys.stderr)
        sys.exit(3)
    a = ap.parse_args()
    srv = ThreadingHTTPServer((a.host, a.port), H)
    srv.api_key = Path(a.api_key_file).read_text().strip() if a.api_key_file else None
    srv.ready_at = time.monotonic() + float(os.environ.get("FAKE_SLOW", "0"))
    print(f"fake llama-server listening on {a.host}:{a.port} argv={sys.argv[1:]}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
