# SPDX-License-Identifier: GPL-2.0-or-later
"""Resource monitoring from /proc and /sys (no dependencies). Every reader returns None when the data is absent."""
import glob
import os
import platform
import threading
import time


def _read(path):
    with open(path) as f:
        return f.read()


def parse_meminfo(text):
    out = {}
    for line in text.splitlines():
        k, _, v = line.partition(":")
        parts = v.split()
        if parts and parts[0].isdigit():
            out[k.strip()] = int(parts[0])      # kB
    return out


def meminfo(path="/proc/meminfo"):
    try:
        return parse_meminfo(_read(path))
    except OSError:
        return {}


def mem_available_mb(path="/proc/meminfo"):
    m = meminfo(path)
    v = m.get("MemAvailable", m.get("MemFree"))
    return v // 1024 if v is not None else None


def rss_mb(pid):
    try:
        for line in _read(f"/proc/{pid}/status").splitlines():
            if line.startswith("VmRSS:"):
                return int(line.split()[1]) / 1024.0
    except (OSError, ValueError, IndexError):
        pass
    return None


def cpu_ticks(pid):
    try:
        s = _read(f"/proc/{pid}/stat")
        f = s[s.rindex(")") + 2:].split()      # comm may contain spaces; fields after it are stable
        return int(f[11]) + int(f[12])          # utime + stime
    except (OSError, ValueError, IndexError):
        return None


def thermal_max_c():
    best = None
    for p in glob.glob("/sys/class/thermal/thermal_zone*/temp"):
        try:
            v = int(_read(p).strip()) / 1000.0
            if -40 < v < 150:
                best = v if best is None else max(best, v)
        except (OSError, ValueError):
            pass
    return best


def battery():
    for d in glob.glob("/sys/class/power_supply/*"):
        try:
            if _read(os.path.join(d, "type")).strip() == "Battery":
                cap = int(_read(os.path.join(d, "capacity")).strip())
                try:
                    status = _read(os.path.join(d, "status")).strip()
                except OSError:
                    status = None
                return {"percent": cap, "status": status}
        except (OSError, ValueError):
            pass
    return None


def cpu_features():
    """Instruction-set features that matter for inference speed, from /proc/cpuinfo."""
    try:
        txt = _read("/proc/cpuinfo")
    except OSError:
        return []
    want = ("asimddp", "i8mm", "sve", "sve2", "bf16", "avx2", "avx512f", "fma", "neon", "asimd")
    flags = set()
    for line in txt.splitlines():
        if line.lower().startswith(("features", "flags")):
            flags.update(line.split(":", 1)[1].split())
    return sorted(f for f in want if f in flags)


def device_info(models_dir="."):
    import shutil
    try:
        free = shutil.disk_usage(models_dir).free // 1024**2
    except OSError:
        free = None
    mi = meminfo()
    return {
        "arch": platform.machine(), "cores": os.cpu_count(), "cpu_features": cpu_features(),
        "mem_total_mb": mi.get("MemTotal", 0) // 1024 or None, "mem_available_mb": mem_available_mb(),
        "disk_free_mb": free, "thermal_max_c": thermal_max_c(), "battery": battery(),
        "kernel": platform.release(), "python": platform.python_version(),
    }


class Sampler(threading.Thread):
    """Samples a process while it works: peak RSS and average CPU (100 = one full core)."""

    def __init__(self, pid, interval=0.25):
        super().__init__(daemon=True)
        self.pid, self.interval, self._stop_ev = pid, interval, threading.Event()
        self.peak_rss_mb = 0.0
        self.samples = 0
        self.max_temp_c = None
        self._t0 = self._k0 = None
        self.cpu_pct = None
        self.battery_start = battery()
        self.battery_end = None

    def run(self):
        self._t0, self._k0 = time.monotonic(), cpu_ticks(self.pid)
        while not self._stop_ev.wait(self.interval):
            self._sample()
        self._sample()
        self.battery_end = battery()

    def _sample(self):
        r = rss_mb(self.pid)
        if r is not None:
            self.peak_rss_mb = max(self.peak_rss_mb, r)
        t = thermal_max_c()
        if t is not None:
            self.max_temp_c = t if self.max_temp_c is None else max(self.max_temp_c, t)
        self.samples += 1
        k1 = cpu_ticks(self.pid)
        if k1 is not None and self._k0 is not None:
            dt = time.monotonic() - self._t0
            if dt > 0:
                self.cpu_pct = 100.0 * ((k1 - self._k0) / os.sysconf("SC_CLK_TCK")) / dt

    def stop(self):
        self._stop_ev.set()
        self.join(timeout=5)
        return {"peak_rss_mb": round(self.peak_rss_mb, 1), "cpu_pct_avg": None if self.cpu_pct is None else round(self.cpu_pct, 1),
                "max_temp_c": self.max_temp_c, "samples": self.samples,
                "battery_start": self.battery_start, "battery_end": self.battery_end}
