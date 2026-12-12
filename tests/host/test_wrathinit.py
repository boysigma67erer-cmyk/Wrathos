#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Behavioural tests for src/wrathinit.c running as PID 1.

The real wrathinit.c is compiled into tests/host/initharness.c with host-safe shims
(see stubs.h) and executed as PID 1 of a throw-away pid namespace, with its console on a
pty. The tests then drive the *session shell* through that pty and send the shutdown
signals BusyBox's halt/poweroff/reboot use.

Needs: Linux, root (setuid/pid namespace), `unshare`, a C compiler, /bin/sh.
Without those the whole module is skipped (it says so; it never fakes a pass).
"""
import os
import pty
import re
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = None
HARNESS = None

RB_POWER_OFF = "0x4321fedc"
RB_HALT = "0xcdef0123"
RB_AUTOBOOT = "0x01234567"


def _skip_reason():
    if not sys.platform.startswith("linux"):
        return "not Linux"
    if os.geteuid() != 0:
        return "needs root (setuid + pid namespace)"
    if not shutil.which("unshare"):
        return "unshare not installed"
    if not (shutil.which("cc") or shutil.which("gcc") or shutil.which("clang")):
        return "no C compiler"
    r = subprocess.run(["unshare", "--fork", "--pid", "--mount-proc", "--kill-child", "true"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if r.returncode != 0:
        return "cannot create a pid namespace here"
    return None


def setUpModule():
    global BUILD, HARNESS
    why = _skip_reason()
    if why:
        raise unittest.SkipTest("wrathinit PID-1 tests skipped: " + why)
    BUILD = tempfile.mkdtemp(prefix="wrathinit-host-")
    os.chmod(BUILD, 0o755)
    HARNESS = os.path.join(BUILD, "initharness")
    cc = shutil.which("cc") or shutil.which("gcc") or shutil.which("clang")
    subprocess.check_call([cc, "-O1", "-g", "-w", "-o", HARNESS, os.path.join(HERE, "initharness.c")])


def tearDownModule():
    if BUILD:
        shutil.rmtree(BUILD, ignore_errors=True)


class Init:
    """One wrathinit instance as PID 1 of its own pid namespace, console on a pty."""

    def __init__(self, cmdline="console=ttyAMA0 quiet", extra_env=None):
        self.dir = tempfile.mkdtemp(prefix="wi-", dir=BUILD)
        os.chmod(self.dir, 0o755)
        self.log = os.path.join(self.dir, "log")
        open(self.log, "w").close()
        cmdf = os.path.join(self.dir, "cmdline")
        with open(cmdf, "w") as f:
            f.write(cmdline + "\n")
        os.makedirs(os.path.join(self.dir, "sysctl"))
        os.makedirs(os.path.join(self.dir, "root", "etc"))
        self.master, self.slave = pty.openpty()
        env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "TERM": "dumb",
            "WRATH_T_CONSOLE": os.ttyname(self.slave),
            "WRATH_T_CMDLINE": cmdf,
            "WRATH_T_SYSCTL": os.path.join(self.dir, "sysctl"),
            "WRATH_T_ROOT": os.path.join(self.dir, "root"),
            "WRATH_T_LOG": self.log,
        }
        env.update(extra_env or {})
        self.err = open(os.path.join(self.dir, "stderr"), "w")
        self.proc = subprocess.Popen(
            ["unshare", "--fork", "--pid", "--mount-proc", "--kill-child", HARNESS],
            env=env, cwd=self.dir, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=self.err)
        self.buf = ""
        self.pos = 0
        self._init_pid = None

    # ---- plumbing -------------------------------------------------------
    def close(self):
        try:
            self.proc.kill()
            self.proc.wait(timeout=5)
        except Exception:
            pass
        for fd in (self.master, self.slave):
            try:
                os.close(fd)
            except OSError:
                pass
        self.err.close()

    def init_pid(self, timeout=5):
        """Host-side pid of the namespace's PID 1 (child of `unshare --fork`)."""
        if self._init_pid:
            return self._init_pid
        end = time.time() + timeout
        while time.time() < end:
            for d in os.listdir("/proc"):
                if not d.isdigit():
                    continue
                try:
                    with open("/proc/%s/stat" % d) as f:
                        ppid = int(f.read().rsplit(")", 1)[1].split()[1])
                except (OSError, IndexError, ValueError):
                    continue
                if ppid == self.proc.pid:
                    self._init_pid = int(d)
                    return self._init_pid
            time.sleep(0.02)
        raise AssertionError("could not find the namespace init process")

    def _pump(self, timeout):
        r, _, _ = select.select([self.master], [], [], timeout)
        if r:
            try:
                d = os.read(self.master, 65536)
            except OSError:
                d = b""
            self.buf += d.decode("utf-8", "replace")

    def expect(self, pattern, timeout=6.0):
        """Wait for regex in console output after the last match; returns (text_before, match)."""
        rx = re.compile(pattern)
        end = time.time() + timeout
        while True:
            m = rx.search(self.buf, self.pos)
            if m:
                before = self.buf[self.pos:m.start()]
                self.pos = m.end()
                return before, m
            if time.time() >= end:
                tail = self.buf[-600:].replace("\r", "")
                raise AssertionError("timeout waiting for %r; console tail:\n%s\nharness stderr:\n%s" % (
                    pattern, tail, self._stderr()))
            self._pump(0.1)

    def _stderr(self):
        try:
            self.err.flush()
            with open(self.err.name) as f:
                return f.read()[-500:]
        except OSError:
            return ""

    def send(self, s):
        os.write(self.master, s.encode())

    def sync(self, timeout=8.0):
        """Wait until the shell is alive and reading input."""
        end = time.time() + timeout
        n = 0
        while time.time() < end:
            n += 1
            self.send("echo S$((%d+1))Y\n" % n)
            try:
                self.expect(r"S%dY" % (n + 1), timeout=0.7)
                return
            except AssertionError:
                continue
        raise AssertionError("shell never became responsive; tail:\n%s" % self.buf[-400:])

    def run(self, command, timeout=6.0):
        """Run a shell command in the session; return exactly its output.

        The markers are arithmetic expansions, so the tty's echo of what we typed
        (`__B$((40+2))__`) can never be mistaken for the shell's real output (`__B42__`)."""
        self.send("echo __B$((40+2))__; " + command + "; echo __E$((40+2))__\n")
        self.expect(r"__B42__", timeout)
        before, _ = self.expect(r"__E42__", timeout)
        return before

    def log_has(self, text, timeout=4.0):
        end = time.time() + timeout
        while time.time() < end:
            with open(self.log) as f:
                if text in f.read():
                    return True
            time.sleep(0.05)
        return False

    def zombies(self):
        init = self.init_pid()
        z = 0
        for d in os.listdir("/proc"):
            if not d.isdigit():
                continue
            try:
                with open("/proc/%s/stat" % d) as f:
                    rest = f.read().rsplit(")", 1)[1].split()
            except (OSError, IndexError):
                continue
            if rest[0] == "Z" and int(rest[1]) == init:
                z += 1
        return z


class PidOneCase(unittest.TestCase):
    def start(self, cmdline="console=ttyAMA0 quiet", env=None):
        i = Init(cmdline, env)
        self.addCleanup(i.close)
        return i


class SessionTests(PidOneCase):
    def test_session_is_unprivileged_with_no_new_privs(self):
        i = self.start()
        i.sync()
        out = i.run("grep -E '^(Uid|NoNewPrivs):' /proc/self/status")
        self.assertRegex(out, r"Uid:\s+1000\s+1000\s+1000\s+1000")
        self.assertRegex(out, r"NoNewPrivs:\s+1")

    def test_admin_flag_gives_root_shell(self):
        i = self.start("console=ttyAMA0 admin")
        i.sync()
        self.assertEqual(i.run("id -u").split()[-1], "0")

    def test_admin_equals_zero_must_not_give_root(self):
        # Fail-closed: 'admin=0' / 'admin=off' must never be read as "enable root".
        for val in ("0", "off", "no", "false"):
            i = self.start("console=ttyAMA0 admin=%s" % val)
            i.sync()
            self.assertEqual(i.run("id -u").split()[-1], "1000", "admin=%s gave a root shell" % val)

    def test_sigint_is_not_ignored_in_session(self):
        # An ignored signal survives execve(): if init ignores SIGINT the shell and every
        # command it starts inherit that, so Ctrl-C can never interrupt anything.
        i = self.start()
        i.sync()
        out = i.run("grep SigIgn /proc/self/status")
        mask = int(re.search(r"SigIgn:\s+([0-9a-f]+)", out).group(1), 16)
        self.assertFalse(mask & (1 << (signal.SIGINT - 1)), "SIGINT is ignored in the session (SigIgn=%x)" % mask)

    def test_ctrl_c_interrupts_a_foreground_command(self):
        i = self.start()
        i.sync()
        i.send("sleep 30\n")
        time.sleep(0.6)
        i.send("\x03")
        i.send("echo CC$((1+1))X\n")
        i.expect(r"CC2X", timeout=4)


class MountTests(PidOneCase):
    def log_text(self, i):
        with open(i.log) as f:
            return f.read()

    def wait_log(self, i, needle, timeout=5.0):
        end = time.time() + timeout
        while time.time() < end:
            if needle in self.log_text(i):
                return True
            time.sleep(0.05)
        return False

    def test_mandatory_mount_failure_powers_off_instead_of_continuing(self):
        # Previously a failed /proc (hidepid) or /tmp mount only printed a line and boot went on with
        # weaker isolation than documented.
        for dst in ("/proc", "/sys", "/dev", "/tmp", "/home/user"):
            i = self.start(env={"WRATH_T_FAIL_MOUNT": dst})
            self.assertTrue(self.wait_log(i, "REBOOT 0x4321fedc"), "no power-off after failed mandatory mount %s" % dst)
            self.assertNotIn("[user]", self.log_text(i))

    def test_optional_mount_failure_only_warns(self):
        i = self.start(env={"WRATH_T_FAIL_MOUNT": "/dev/shm"})
        i.sync()
        self.assertEqual(i.run("id -u").split()[-1], "1000")
        self.assertNotIn("REBOOT", self.log_text(i))


class DhcpTests(PidOneCase):
    def test_udhcpc_is_not_started_with_quit_after_lease(self):
        # `-q` makes udhcpc exit after the first lease, so it would never renew it.
        i = self.start("console=ttyAMA0 net=on")
        i.sync()
        with open(i.log) as f:
            line = [l for l in f if l.startswith("SYSTEM udhcpc")][0]
        self.assertNotRegex(line, r"\s-\w*q")
        self.assertIn("-n", line)


class ShutdownTests(PidOneCase):
    def test_poweroff_signal_while_shell_running(self):
        i = self.start(); i.sync()
        os.kill(i.init_pid(), signal.SIGUSR2)
        self.assertTrue(i.log_has("REBOOT " + RB_POWER_OFF), "no power-off after SIGUSR2")
        self.assertTrue(i.log_has("KILLALL 15") and i.log_has("KILLALL 9"), "init did not TERM then KILL everything")

    def test_halt_signal_while_shell_running(self):
        i = self.start(); i.sync()
        os.kill(i.init_pid(), signal.SIGUSR1)
        self.assertTrue(i.log_has("REBOOT " + RB_HALT))

    def test_reboot_signal_while_shell_running(self):
        i = self.start(); i.sync()
        os.kill(i.init_pid(), signal.SIGTERM)
        self.assertTrue(i.log_has("REBOOT " + RB_AUTOBOOT))

    def test_signal_arriving_at_the_menu_is_not_lost(self):
        # e.g. a background job started by an admin shell runs `poweroff` after the shell exited.
        i = self.start(); i.sync()
        i.send("exit\n")
        i.expect(r"power off")
        os.kill(i.init_pid(), signal.SIGUSR2)
        self.assertTrue(i.log_has("REBOOT " + RB_POWER_OFF, timeout=4), "SIGUSR2 at the menu was swallowed")

    def test_menu_p_powers_off_and_r_reboots(self):
        i = self.start(); i.sync()
        i.send("exit\n"); i.expect(r"power off"); i.send("p")
        self.assertTrue(i.log_has("REBOOT " + RB_POWER_OFF))
        j = self.start(); j.sync()
        j.send("exit\n"); j.expect(r"power off"); j.send("r")
        self.assertTrue(j.log_has("REBOOT " + RB_AUTOBOOT))

    def test_enter_at_menu_starts_a_fresh_working_session(self):
        i = self.start(); i.sync()
        i.send("exit\n"); i.expect(r"power off"); i.send("\n")
        i.sync()
        self.assertEqual(i.run("id -u").split()[-1], "1000")


class RobustnessTests(PidOneCase):
    def test_orphans_are_reaped_while_idle_at_menu(self):
        i = self.start(); i.sync()
        i.send("(sleep 0.2 &)\n")
        time.sleep(0.1)
        i.send("exit\n"); i.expect(r"power off")
        time.sleep(1.0)
        self.assertEqual(i.zombies(), 0, "a dead orphan was left as a zombie while init idled at the menu")

    def test_shutdown_signal_never_lost_around_session_exit(self):
        # The signal lands at a different point of the exit -> menu transition every trial
        # (inside waitpid, between session() and the menu, inside the menu read ...).
        import random
        rnd = random.Random(20261210)
        for trial in range(40):
            i = self.start()
            i.sync()
            pid = i.init_pid()
            i.send("exit\n")
            time.sleep(rnd.uniform(0.0, 0.03))
            os.kill(pid, signal.SIGUSR2)
            self.assertTrue(i.log_has("REBOOT " + RB_POWER_OFF, timeout=3),
                            "trial %d: shutdown signal was lost" % trial)
            i.close()

    def test_session_churn_then_shutdown(self):
        i = self.start(); i.sync()
        for _ in range(25):
            i.send("exit\n"); i.expect(r"power off", timeout=5); i.send("\n"); i.sync()
        os.kill(i.init_pid(), signal.SIGUSR2)
        self.assertTrue(i.log_has("REBOOT " + RB_POWER_OFF), "power-off after 25 session restarts failed")


if __name__ == "__main__":
    unittest.main(verbosity=2)
