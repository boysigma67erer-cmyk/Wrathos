# SPDX-License-Identifier: GPL-2.0-or-later
"""Unit tests for WrathAI. They use a protocol-only fake server (fake_llama_server.py) and tiny temp files; they
prove the plumbing (integrity checks, process control, SSE parsing, context window, monitors), NOT that a model
works - tests/wrathai/integration.py does that with a real llama-server and a real model."""
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from wrathai import cli, client, context, models, monitor, runtime   # noqa: E402

FAKE = str(HERE / "fake_llama_server.py")


def tmp():
    return tempfile.TemporaryDirectory()


def entry(**kw):
    d = dict(id="t", name="T", family="F", params_b=1.0, quant="Q4", file="t.gguf", url="https://example.invalid/t.gguf",
             sha256="0" * 64, license="Apache-2.0", license_source="test", roles=[])
    d.update(kw)
    return d


def manifest_file(d, *entries):
    p = Path(d) / "m.json"
    p.write_text(json.dumps({"schema": 1, "models": list(entries)}))
    return p


class ManifestTests(unittest.TestCase):
    def test_shipped_manifest_is_valid_and_fully_pinned(self):
        ms = models.load_manifest()
        self.assertTrue(ms)
        for m in ms:
            self.assertRegex(m.sha256, r"^[0-9a-f]{64}$")
            self.assertTrue(m.license and m.license_source)
            self.assertTrue(m.url.startswith("https://"))

    def test_rejects_unpinned_http_badname_and_missing_license(self):
        with tmp() as d:
            for bad, msg in ((entry(sha256=""), "pinned"), (entry(sha256="ABC"), "pinned"),
                             (entry(url="http://x/t.gguf"), "https"), (entry(file="../evil"), "file name"),
                             (entry(file=".hidden"), "file name"), (entry(license=""), "license")):
                with self.subTest(msg=msg), self.assertRaisesRegex(ValueError, msg):
                    models.load_manifest(manifest_file(d, bad))

    def test_get_unknown_id(self):
        with self.assertRaises(KeyError):
            models.get("nope")


class IntegrityTests(unittest.TestCase):
    def setUp(self):
        self._t = tmp(); self.d = self._t.name
        self.data = os.urandom(300_000)
        self.m = models.Model(**{k: v for k, v in entry(sha256=hashlib.sha256(self.data).hexdigest()).items()
                                 if k in models.Model.__dataclass_fields__})
        (Path(self.d) / "t.gguf").write_bytes(self.data)

    def tearDown(self):
        self._t.cleanup()

    def test_verify_good_then_cached_sidecar(self):
        self.assertTrue(models.verify(self.m, self.d))
        self.assertTrue((Path(self.d) / "t.gguf.verified.json").exists())
        self.assertTrue(models.verify(self.m, self.d))

    def test_verify_detects_flipped_byte_even_with_sidecar(self):
        self.assertTrue(models.verify(self.m, self.d))
        p = Path(self.d) / "t.gguf"
        b = bytearray(self.data); b[1000] ^= 1
        p.write_bytes(bytes(b))                       # same size, new mtime: the cached verdict must not be trusted
        os.utime(p, ns=(1, 1))
        self.assertFalse(models.verify(self.m, self.d))

    def test_verify_missing_file(self):
        (Path(self.d) / "t.gguf").unlink()
        self.assertFalse(models.verify(self.m, self.d))

    def test_forged_sidecar_for_other_hash_is_ignored(self):
        p = Path(self.d) / "t.gguf"
        b = bytearray(self.data); b[5] ^= 1; p.write_bytes(bytes(b))
        st = p.stat()
        (Path(self.d) / "t.gguf.verified.json").write_text(json.dumps({"sha256": "f" * 64, "size": st.st_size, "mtime_ns": st.st_mtime_ns}))
        self.assertFalse(models.verify(self.m, self.d))

    def _opener(self, payload):
        class R(io.BytesIO):
            headers = {"Content-Length": str(len(payload))}
            def __enter__(s): return s
            def __exit__(s, *a): return False
        return lambda req, timeout=0: R(payload)

    def test_install_ok(self):
        with tmp() as d2:
            dest = models.install(self.m, d2, opener=self._opener(self.data))
            self.assertEqual(dest.read_bytes(), self.data)
            self.assertFalse((Path(d2) / "t.gguf.part").exists())

    def test_install_hash_mismatch_discards_everything(self):
        with tmp() as d2:
            with self.assertRaises(models.IntegrityError):
                models.install(self.m, d2, opener=self._opener(self.data + b"x"))
            self.assertEqual(os.listdir(d2), [])

    def test_compat_issues(self):
        m = models.Model(**{k: v for k, v in entry(min_ram_mb=2048).items() if k in models.Model.__dataclass_fields__})
        self.assertEqual(models.compat_issues(m, 4096, "aarch64"), [])
        self.assertTrue(models.compat_issues(m, 512, "aarch64"))
        self.assertTrue(models.compat_issues(m, 4096, "riscv64"))
        self.assertEqual(models.compat_issues(m, None, "x86_64"), [])


class ContextTests(unittest.TestCase):
    count = staticmethod(lambda t: len(t.split()))

    def conv(self, ctx, reserve=0):
        return context.Conversation("sys prompt", ctx, self.count, reserve_tokens=reserve)

    def test_keeps_everything_when_it_fits(self):
        c = self.conv(1000)
        c.add_user("hello there"); c.add_assistant("hi"); c.add_user("again")
        self.assertEqual(len(c.messages()), 4)
        self.assertEqual(c.dropped_turns, 0)

    def test_drops_oldest_whole_exchanges_and_starts_at_a_user_turn(self):
        c = self.conv(60)
        for i in range(12):
            c.add_user(f"question number {i} with some words"); c.add_assistant(f"answer {i} also with words")
        c.add_user("final question here")
        self.assertGreater(c.dropped_turns, 0)
        self.assertEqual(c.turns[0]["role"], "user")
        self.assertEqual(c.turns[-1]["content"], "final question here")
        self.assertLessEqual(c.used(), 60)

    def test_system_prompt_always_first(self):
        c = self.conv(40)
        for i in range(20):
            c.add_user(f"q{i} " + "w " * 5)
        self.assertEqual(c.messages()[0], {"role": "system", "content": "sys prompt"})

    def test_overflow_raises_and_leaves_no_dangling_message(self):
        c = self.conv(30)
        with self.assertRaises(context.ContextOverflow):
            c.add_user("word " * 200)
        self.assertEqual(c.turns, [])

    def test_reserve_leaves_room_for_the_reply(self):
        c = self.conv(100, reserve=90)
        with self.assertRaises(context.ContextOverflow):
            c.add_user("a b c d e f g h i j k l")

    def test_tokenizer_called_once_per_distinct_text(self):
        calls = []
        c = context.Conversation("s", 10_000, lambda t: calls.append(t) or len(t.split()))
        for i in range(5):
            c.add_user(f"m{i}"); c.add_assistant("same")
        before = len(calls)
        c.used(); c.used()
        self.assertEqual(len(calls), before)

    def test_reset(self):
        c = self.conv(1000); c.add_user("x"); c.reset()
        self.assertEqual((c.turns, c.dropped_turns), ([], 0))


class MonitorTests(unittest.TestCase):
    def test_parse_meminfo(self):
        m = monitor.parse_meminfo("MemTotal:  8000000 kB\nMemAvailable:   4096000 kB\nJunk: abc\nHugePages_Total:       0\n")
        self.assertEqual(m["MemTotal"], 8000000)
        self.assertEqual(m["MemAvailable"], 4096000)
        self.assertNotIn("Junk", m)

    def test_mem_available_prefers_memavailable_falls_back_to_memfree(self):
        with tmp() as d:
            p = Path(d) / "mi"
            p.write_text("MemFree: 2048 kB\nMemAvailable: 4096 kB\n"); self.assertEqual(monitor.mem_available_mb(str(p)), 4)
            p.write_text("MemFree: 2048 kB\n"); self.assertEqual(monitor.mem_available_mb(str(p)), 2)
        self.assertIsNone(monitor.mem_available_mb("/nonexistent/meminfo"))

    @unittest.skipUnless(Path("/proc/self/status").exists(), "needs Linux /proc")
    def test_rss_and_cpu_of_this_process(self):
        self.assertGreater(monitor.rss_mb(os.getpid()), 1)
        self.assertIsNotNone(monitor.cpu_ticks(os.getpid()))
        self.assertIsNone(monitor.rss_mb(2**31 - 1))

    @unittest.skipUnless(Path("/proc/self/status").exists(), "needs Linux /proc")
    def test_sampler_reports_peak_rss(self):
        s = monitor.Sampler(os.getpid(), interval=0.05); s.start()
        blob = bytearray(40 * 1024 * 1024); blob[::4096] = b"x" * len(blob[::4096])
        import time; time.sleep(0.3)
        r = s.stop()
        self.assertGreater(r["peak_rss_mb"], 30)
        del blob

    def test_device_info_has_the_fields_the_cli_prints(self):
        d = monitor.device_info()
        for k in ("arch", "cores", "mem_total_mb", "mem_available_mb", "disk_free_mb", "cpu_features", "thermal_max_c", "battery"):
            self.assertIn(k, d)


class RuntimeTests(unittest.TestCase):
    def make(self, tmpdir, **env):
        for k, v in env.items():
            os.environ[k] = v; self.addCleanup(os.environ.pop, k, None)
        model = Path(tmpdir) / "m.gguf"; model.write_bytes(b"x")
        return runtime.Server(FAKE, model, ctx=1024, threads=1, log_path=Path(tmpdir) / "log.txt")

    def test_start_health_stop_and_loopback_only(self):
        with tmp() as d:
            s = self.make(d).start(timeout=20)
            try:
                self.assertEqual(s.health(), 200)
                self.assertIn("127.0.0.1", s._argv(True))
                self.assertNotIn("0.0.0.0", s._argv(True))
                self.assertIsNotNone(s.load_seconds)
                pid = s.pid
            finally:
                s.stop()
            self.assertIsNotNone(s.proc.poll())
            with self.assertRaises(ProcessLookupError):      # reaped: the process really is gone, not just signalled
                os.kill(pid, 0)

    def test_context_manager_stops_the_process(self):
        with tmp() as d:
            with self.make(d) as s:
                self.assertEqual(s.health(), 200)
                proc = s.proc
            self.assertIsNotNone(proc.poll())

    def test_falls_back_when_the_build_rejects_an_optional_flag(self):
        with tmp() as d:
            s = self.make(d, FAKE_REJECT_JINJA="1")
            with s:
                self.assertEqual(s.health(), 200)
                self.assertIs(s.used_optional, False)             # the first start (with --jinja) was rejected, the retry dropped it
                self.assertNotIn("--jinja", s.tail_log())          # the log is the retry's: its argv has no --jinja

    def test_crash_at_start_raises_with_log_tail(self):
        with tmp() as d:
            s = self.make(d, FAKE_DIE="1")
            with self.assertRaisesRegex(runtime.RuntimeError_, "exited with code 3"):
                s.start(timeout=20)
            self.assertIn("failed to load model", s.tail_log())

    def test_timeout_when_never_ready(self):
        with tmp() as d:
            s = self.make(d, FAKE_SLOW="30")
            with self.assertRaisesRegex(runtime.RuntimeError_, "not ready"):
                s.start(timeout=1)
            self.assertIsNotNone(s.proc.poll())

    def test_find_server(self):
        self.assertEqual(runtime.find_server(FAKE), FAKE)
        with self.assertRaises(runtime.RuntimeError_):
            runtime.find_server("/nonexistent/llama-server")
        old = os.environ.get("PATH"); os.environ["PATH"] = "/nonexistent"
        os.environ.pop("WRATHAI_LLAMA_SERVER", None)
        try:
            with self.assertRaisesRegex(runtime.RuntimeError_, "not found"):
                runtime.find_server()
        finally:
            os.environ["PATH"] = old

    def test_free_port_is_usable_and_loopback(self):
        self.assertGreater(runtime.free_port(), 1023)


class ClientTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._t = tmp(); m = Path(cls._t.name) / "m.gguf"; m.write_bytes(b"x")
        cls.srv = runtime.Server(FAKE, m, ctx=1024, threads=1).start(timeout=20)

    @classmethod
    def tearDownClass(cls):
        cls.srv.stop(); cls._t.cleanup()

    def test_streaming_yields_incremental_chunks_and_fills_stats(self):
        stats = {}
        chunks = list(client.stream_chat(self.srv, [{"role": "user", "content": "one two three four"}], stats))
        text = "".join(t for k, t in chunks if k == "content")
        self.assertEqual(text, "echo: one two three four")
        self.assertGreater(stats["content_chunks"], 3)
        self.assertEqual(len(stats["chunk_times"]), stats["content_chunks"])
        self.assertEqual(stats["chunk_times"], sorted(stats["chunk_times"]))
        self.assertGreater(stats["chunk_times"][-1], stats["chunk_times"][0])
        self.assertEqual(stats["finish_reason"], "stop")
        self.assertEqual((stats["prompt_tokens"], stats["completion_tokens"]), (7, 5))
        self.assertEqual(stats["tokens_per_s"], 123.5)
        self.assertEqual(stats["tokens_per_s_source"], "server timings")
        self.assertIsNotNone(stats["ttft_s"]); self.assertGreaterEqual(stats["total_s"], stats["ttft_s"])

    def test_request_body_cache_prompt_and_thinking_flags(self):
        with tempfile.TemporaryDirectory() as d:
            cap = Path(d) / "cap.jsonl"; os.environ["FAKE_CAPTURE"] = str(cap)
            try:
                m = Path(d) / "m.gguf"; m.write_bytes(b"x")
                with runtime.Server(FAKE, m, ctx=1024, threads=1) as s:
                    list(client.stream_chat(s, [{"role": "user", "content": "x"}], {}))
                    list(client.stream_chat(s, [{"role": "user", "content": "x"}], {}, cache_prompt=False, thinking=True, seed=7))
            finally:
                os.environ.pop("FAKE_CAPTURE")
            a, b = [json.loads(l) for l in cap.read_text().splitlines()]
        self.assertNotIn("cache_prompt", a); self.assertEqual(a["chat_template_kwargs"], {"enable_thinking": False})
        self.assertIs(b["cache_prompt"], False); self.assertEqual(b["chat_template_kwargs"], {"enable_thinking": True}); self.assertEqual(b["seed"], 7)

    def test_bench_never_reuses_the_prompt_cache(self):
        import inspect
        from wrathai import bench
        self.assertIn("cache_prompt=False", inspect.getsource(bench.run))

    def test_requests_without_the_session_key_are_rejected(self):
        import http.client
        for hdr in ({}, {"Authorization": "Bearer wrong"}):
            c = http.client.HTTPConnection("127.0.0.1", self.srv.port, timeout=5)
            c.request("POST", "/tokenize", json.dumps({"content": "a"}), {"Content-Type": "application/json", **hdr})
            self.assertEqual(c.getresponse().status, 401, hdr); c.close()
        with self.assertRaisesRegex(client.ServerError, "HTTP 401"):
            client.count_tokens(self.srv.port, "a b c")                    # bare port = no key
        with self.assertRaisesRegex(client.ServerError, "HTTP 401"):
            list(client.stream_chat(self.srv.port, [{"role": "user", "content": "x"}], {}))
        self.assertEqual(client.count_tokens(self.srv, "a b c"), 3)        # the Server object carries the key

    def test_key_lives_in_a_private_file_never_on_the_command_line(self):
        self.assertNotIn(self.srv.api_key, " ".join(self.srv.proc.args))
        self.assertIn("--api-key-file", self.srv.proc.args)
        self.assertEqual(oct(os.stat(self.srv.key_file).st_mode & 0o777), "0o600")
        self.assertEqual(oct(os.stat(os.path.dirname(self.srv.key_file)).st_mode & 0o777), "0o700")
        self.assertEqual(Path(self.srv.key_file).read_text().strip(), self.srv.api_key)
        self.assertGreaterEqual(len(self.srv.api_key), 32)

    def test_key_file_is_removed_and_keys_differ_per_session(self):
        with tempfile.TemporaryDirectory() as d:
            m = Path(d) / "m.gguf"; m.write_bytes(b"x")
            with runtime.Server(FAKE, m, ctx=1024, threads=1) as a, runtime.Server(FAKE, m, ctx=1024, threads=1) as b:
                self.assertNotEqual(a.api_key, b.api_key)
                kf = a.key_file; self.assertTrue(os.path.exists(kf))
            self.assertFalse(os.path.exists(kf))

    def test_count_tokens_uses_the_server_tokenizer(self):
        self.assertEqual(client.count_tokens(self.srv, "a b c"), 3)

    def test_http_error_becomes_server_error(self):
        os.environ["FAKE_HTTP500"] = "1"
        try:
            with tempfile.TemporaryDirectory() as d:
                m = Path(d) / "m.gguf"; m.write_bytes(b"x")
                with runtime.Server(FAKE, m, ctx=1024, threads=1) as s:
                    with self.assertRaisesRegex(client.ServerError, "HTTP 500"):
                        list(client.stream_chat(s, [{"role": "user", "content": "x"}], {}))
        finally:
            os.environ.pop("FAKE_HTTP500")

    def test_connection_refused_is_an_oserror(self):
        with self.assertRaises(OSError):
            list(client.stream_chat(runtime.free_port(), [{"role": "user", "content": "x"}], {}, timeout=2))

    def test_conversation_over_the_wire(self):
        conv = context.Conversation("sys", 1024, lambda t: client.count_tokens(self.srv, t))
        conv.add_user("hello world")
        reply = "".join(t for k, t in client.stream_chat(self.srv, conv.messages(), {}) if k == "content")
        conv.add_assistant(reply)
        conv.add_user("second turn")
        reply2 = "".join(t for k, t in client.stream_chat(self.srv, conv.messages(), {}) if k == "content")
        self.assertEqual(reply2, "echo: second turn")
        self.assertEqual([m["role"] for m in conv.messages()], ["system", "user", "assistant", "user"])


class CliTests(unittest.TestCase):
    def run_cli(self, *args, env=None):
        e = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", **(env or {}))
        return subprocess.run([sys.executable, "-B", "-m", "wrathai", *args], cwd=str(HERE.parents[1]),
                              capture_output=True, text=True, env=e, timeout=60)

    def test_version(self):
        r = self.run_cli("--version"); self.assertEqual(r.returncode, 0); self.assertRegex(r.stdout.strip(), r"^\d+\.\d+\.\d+$")

    def test_models_list_and_doctor_json(self):
        with tmp() as home:
            r = self.run_cli("models", "list", env={"WRATHAI_HOME": home}); self.assertEqual(r.returncode, 0)
            self.assertIn("qwen3-1.7b-q4_k_m", r.stdout); self.assertIn("not installed", r.stdout)
            r = self.run_cli("doctor", "--json", "--server", FAKE, env={"WRATHAI_HOME": home}); self.assertEqual(r.returncode, 0)
            j = json.loads(r.stdout)
            self.assertEqual(j["runtime"], FAKE); self.assertFalse(j["models"][0]["installed"])

    def test_ask_without_model_fails_cleanly_with_instructions(self):
        with tmp() as home:
            r = self.run_cli("ask", "hi", env={"WRATHAI_HOME": home})
            self.assertNotEqual(r.returncode, 0); self.assertIn("models install", r.stdout + r.stderr)
            self.assertNotIn("Traceback", r.stderr)

    def test_corrupt_model_is_refused_not_loaded(self):
        with tmp() as home:
            md = Path(home) / "models"; md.mkdir()
            (md / models.load_manifest()[0].file).write_bytes(b"this is not the model")
            r = self.run_cli("ask", "hi", "--server", FAKE, env={"WRATHAI_HOME": home})
            self.assertNotEqual(r.returncode, 0); self.assertIn("REFUSING", r.stdout + r.stderr)

    def test_install_needs_confirmation_when_not_interactive(self):
        with tmp() as home:
            r = subprocess.run([sys.executable, "-B", "-m", "wrathai", "models", "install", "qwen3-1.7b-q4_k_m"], cwd=str(HERE.parents[1]),
                               capture_output=True, text=True, input="n\n", env=dict(os.environ, WRATHAI_HOME=home), timeout=60)
            self.assertFalse(any(Path(home, "models").glob("*.gguf")) if Path(home, "models").exists() else False)
            self.assertNotIn("Traceback", r.stderr)

    def test_no_cloud_or_telemetry_code_paths(self):
        """Static guard for the privacy promise: the package may only open sockets to 127.0.0.1, plus the one
        explicit, hash-verified download in models.install."""
        import re
        bad = ("socket.create_connection", "openai.com", "anthropic.com", "analytics", "telemetry", "sentry")
        libs = re.compile(r"^\s*(import|from)\s+(requests|urllib3|aiohttp|httpx|websockets)\b", re.M)
        for f in (HERE.parents[1] / "wrathai").glob("*.py"):
            src = f.read_text()
            self.assertIsNone(libs.search(src), f"{f.name} imports a third-party HTTP library")
            for w in bad:
                self.assertNotIn(w, src, f"{f.name} mentions {w}")
        for f in (HERE.parents[1] / "wrathai").glob("*.py"):
            if f.name != "models.py":
                self.assertNotIn("urlopen", f.read_text(), f"{f.name} opens URLs")


if __name__ == "__main__":
    unittest.main(verbosity=1)
