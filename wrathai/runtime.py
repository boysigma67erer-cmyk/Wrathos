# SPDX-License-Identifier: GPL-2.0-or-later
"""Starts and stops a local `llama-server` (llama.cpp). It always binds 127.0.0.1 (WrathAI never listens on the network)
and requires a random per-session API key, so other local processes cannot simply use the model."""
import http.client
import os
import secrets
import shutil
import signal
import socket
import subprocess
import tempfile
import time
from pathlib import Path

HOST = "127.0.0.1"


class RuntimeError_(Exception):
    pass


def find_server(explicit=None):
    for cand in (explicit, os.environ.get("WRATHAI_LLAMA_SERVER")):
        if cand:
            if os.access(cand, os.X_OK):
                return cand
            raise RuntimeError_(f"llama-server not executable: {cand}")
    found = shutil.which("llama-server")
    if found:
        return found
    raise RuntimeError_("llama-server not found. Build llama.cpp (docs/wrathai/BUILD_GUIDE.md) and set WRATHAI_LLAMA_SERVER=/path/to/llama-server")


def free_port():
    with socket.socket() as s:
        s.bind((HOST, 0))
        return s.getsockname()[1]


class Server:
    OPTIONAL_FLAGS = ["--jinja"]      # dropped automatically if this llama.cpp build rejects them

    def __init__(self, binary, model_path, ctx=4096, threads=None, log_path=None, extra=()):
        self.binary, self.model_path, self.ctx = binary, str(model_path), int(ctx)
        self.threads = threads or max(1, (os.cpu_count() or 2) // 2 if (os.cpu_count() or 2) > 4 else (os.cpu_count() or 1))
        self.log_path = Path(log_path) if log_path else None
        self.extra = list(extra)
        self.proc = None
        self.used_optional = None      # False if this llama.cpp build rejected optional flags and they were dropped
        self.port = None
        self.load_seconds = None
        self._log = None
        self.api_key = secrets.token_urlsafe(32)     # per session; the server rejects requests without it
        self._keydir = None
        self.key_file = None

    def _make_key_file(self):
        """The key goes in a file (mode 0600, in a mode-0700 directory), never on the command line, where `ps` shows it."""
        if self.key_file:
            return
        self._keydir = tempfile.mkdtemp(prefix="wrathai-")
        self.key_file = os.path.join(self._keydir, "api-key")
        fd = os.open(self.key_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(self.api_key + "\n")

    def _argv(self, optional):
        return [self.binary, "-m", self.model_path, "--host", HOST, "--port", str(self.port), "-c", str(self.ctx),
                "-t", str(self.threads), "--api-key-file", self.key_file or "<key file>"] + (self.OPTIONAL_FLAGS if optional else []) + self.extra

    def _spawn(self, optional):
        self.used_optional = optional
        self._make_key_file()
        self.port = free_port()
        if self._log:
            self._log.close()
        self._log = open(self.log_path, "wb") if self.log_path else subprocess.DEVNULL
        self.proc = subprocess.Popen(self._argv(optional), stdout=self._log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)

    def start(self, timeout=300):
        t0 = time.monotonic()
        self._spawn(True)
        retried = False
        while True:
            if self.proc.poll() is not None:
                if not retried and time.monotonic() - t0 < 20 and self._rejected_flag():
                    retried = True        # this llama.cpp build does not know an optional flag
                    self._spawn(False)
                    continue
                self.stop()
                raise RuntimeError_(f"llama-server exited with code {self.proc.returncode}\n{self.tail_log()}")
            if self.health() == 200:
                self.load_seconds = time.monotonic() - t0
                return self
            if time.monotonic() - t0 > timeout:
                self.stop()
                raise RuntimeError_(f"llama-server not ready after {timeout}s\n{self.tail_log()}")
            time.sleep(0.2)

    def _rejected_flag(self):
        t = self.tail_log().lower()
        return "invalid argument" in t or "unknown argument" in t or "unrecognized" in t

    def health(self):
        try:
            c = http.client.HTTPConnection(HOST, self.port, timeout=2)
            c.request("GET", "/health", headers={"Authorization": "Bearer " + self.api_key})
            code = c.getresponse().status
            c.close()
            return code
        except (OSError, http.client.HTTPException):
            return None

    def tail_log(self, n=25):
        if not self.log_path or not self.log_path.exists():
            return ""
        return "\n".join(self.log_path.read_text(errors="replace").splitlines()[-n:])

    @property
    def pid(self):
        return self.proc.pid if self.proc else None

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.send_signal(signal.SIGTERM)
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()
        if self._log not in (None, subprocess.DEVNULL):
            self._log.close()
            self._log = None
        if self._keydir:
            shutil.rmtree(self._keydir, ignore_errors=True)
            self._keydir, self.key_file = None, None

    def __enter__(self):
        return self.start()

    def __exit__(self, *a):
        self.stop()
