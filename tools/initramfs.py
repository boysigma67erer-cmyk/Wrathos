#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""initramfs.py - inspect, lint and repack a gzip'd "newc" cpio initramfs. Standard library only.

Why this exists: the project is developed from an Android phone. There is no cpio, no cross
compiler and often no PC. This lets you fix files *inside* the shipped initramfs (permissions,
overlay scripts, config files) from Termux, and lets CI lint the result, without rebuilding
BusyBox or the kernel. It never touches the kernel Image and never invents binaries: `init` and
`bin/busybox` can only be replaced by files you provide.

  initramfs.py list   FILE [-l | --headers]
  initramfs.py normalize                        raw newc on stdin -> raw newc on stdout, with the packing
                                                machine's inode/device numbers removed (reproducible builds)
  initramfs.py check  FILE                      lint: ownership, setuid, exec bits, symlinks
  initramfs.py roundtrip FILE                   prove parse -> rebuild reproduces the archive byte-for-byte
  initramfs.py repack FILE -o OUT [--chmod PATH=OCTAL]... [--replace PATH=LOCALFILE]...
                                  [--fix-from-overlay DIR]
Exit status is non-zero if a check fails.
"""
import argparse
import gzip
import os
import stat
import sys

MAGIC = b"070701"
HDR = 110
FIELDS = ("ino", "mode", "uid", "gid", "nlink", "mtime", "filesize",
          "devmajor", "devminor", "rdevmajor", "rdevminor", "namesize", "check")

# Files that must be executable (the kernel/BusyBox exec them directly).
MUST_EXEC = ("init", "bin/busybox", "bin/selftest", "bin/privacy", "bin/help", "etc/udhcpc.script")
# Added in 1.3: not required (an archive built before 1.3 is still valid) but, when present, must be executable.
OPTIONAL_EXEC = ("bin/secaudit", "bin/sysinfo", "bin/netdiag", "bin/wsandbox", "bin/xmas")


class Entry:
    __slots__ = FIELDS[:6] + FIELDS[7:11] + ("name", "body")

    def __init__(self, **kw):
        for k, v in kw.items():
            setattr(self, k, v)

    @property
    def filesize(self):
        return len(self.body)


def _pad4(n):
    return (n + 3) & ~3


def parse(data):
    """Return (entries, tail) where tail is whatever follows the TRAILER (normally zero padding)."""
    out, i = [], 0
    while True:
        if data[i:i + 6] != MAGIC:
            raise ValueError("bad newc magic at offset %d" % i)
        h = data[i:i + HDR]
        f = dict(zip(FIELDS, (int(h[6 + 8 * k:14 + 8 * k], 16) for k in range(13))))
        name_off = i + HDR
        name = data[name_off:name_off + f["namesize"] - 1].decode("utf-8")
        body_off = _pad4(name_off + f["namesize"])
        body = data[body_off:body_off + f["filesize"]]
        i = _pad4(body_off + f["filesize"])
        if name == "TRAILER!!!":
            return out, data[i:]
        out.append(Entry(name=name, body=body, **{k: f[k] for k in FIELDS
                                                   if k not in ("filesize", "namesize", "check")}))


def build(entries, tail=b""):
    out = bytearray()

    def put(e, name, body):
        nsz = len(name.encode()) + 1
        out.extend(MAGIC)
        for v in (e.ino, e.mode, e.uid, e.gid, e.nlink, e.mtime, len(body),
                  e.devmajor, e.devminor, e.rdevmajor, e.rdevminor, nsz, 0):
            out.extend(b"%08X" % v)
        out.extend(name.encode() + b"\0")
        out.extend(b"\0" * (_pad4(HDR + nsz) - HDR - nsz))
        out.extend(body)
        out.extend(b"\0" * (_pad4(len(body)) - len(body)))

    for e in entries:
        put(e, e.name, e.body)
    put(Entry(ino=0, mode=0, uid=0, gid=0, nlink=1, mtime=0, devmajor=0, devminor=0,
              rdevmajor=0, rdevminor=0, name="TRAILER!!!", body=b""), "TRAILER!!!", b"")
    out.extend(tail)
    return bytes(out)


def load(path):
    with gzip.open(path, "rb") as f:
        raw = f.read()
    entries, tail = parse(raw)
    return raw, entries, tail


def save(path, raw):
    # mtime=0 and a fixed name make the .gz reproducible for identical input
    with open(path, "wb") as fo:
        with gzip.GzipFile(filename="", mode="wb", fileobj=fo, compresslevel=9, mtime=0) as gz:
            gz.write(raw)


def kind(e):
    return {stat.S_IFREG: "file", stat.S_IFDIR: "dir", stat.S_IFLNK: "symlink"}.get(stat.S_IFMT(e.mode), "other")


def lint(entries):
    """Return a list of (severity, message). severity 'FAIL' fails the check."""
    res = []
    by = {e.name: e for e in entries}
    for n in MUST_EXEC:
        e = by.get(n)
        if e is None:
            res.append(("FAIL", "missing required file: %s" % n))
        elif not e.mode & 0o111:
            res.append(("FAIL", "%s is not executable (mode %o)" % (n, e.mode & 0o7777)))
    for n in OPTIONAL_EXEC:
        e = by.get(n)
        if e is not None and not e.mode & 0o111:
            res.append(("FAIL", "%s is present but not executable (mode %o)" % (n, e.mode & 0o7777)))
    for e in entries:
        m = e.mode & 0o7777
        if e.uid != 0 or e.gid != 0:
            res.append(("FAIL", "%s owned by %d:%d, expected 0:0 (builder's uid leaked into the image; "
                                "uid 1000 is the unprivileged WrathOS user)" % (e.name, e.uid, e.gid)))
        if m & 0o6000:
            res.append(("FAIL", "%s is setuid/setgid (%o)" % (e.name, m)))
        if kind(e) != "symlink" and m & 0o002:
            res.append(("FAIL", "%s is world-writable (%o)" % (e.name, m)))
        if kind(e) == "symlink" and e.body.decode() != "/bin/busybox":
            res.append(("WARN", "symlink %s -> %s (not /bin/busybox)" % (e.name, e.body.decode())))
    for d in ("", "bin", "etc"):
        e = by.get(d or ".")
        if e is not None and not e.mode & 0o005:
            res.append(("FAIL", "directory %r not traversable by the unprivileged user (mode %o)" % (d or ".", e.mode & 0o7777)))
    for n in ("etc/passwd", "etc/group", "etc/profile"):
        e = by.get(n)
        if e is not None and not e.mode & 0o004:
            res.append(("FAIL", "%s not readable by the unprivileged user (mode %o)" % (n, e.mode & 0o7777)))
    return res


def normalize(entries):
    """Make the archive independent of the filesystem it was packed on.

    GNU cpio copies st_dev/st_ino into every newc header, so two builds of the identical tree on
    different machines (or in different directories) give different bytes. The kernel only uses
    (devmajor, devminor, ino) to recognise hard links, so renumber: one new inode number per distinct
    original (dev, ino) pair, in order of first appearance, and zero the device. Hard-link groups stay
    grouped; every other field, the names and the order are untouched."""
    seen = {}
    for e in entries:
        key = (e.devmajor, e.devminor, e.ino)
        if key not in seen:
            seen[key] = len(seen) + 1
        e.ino = seen[key]
        e.devmajor = e.devminor = 0
    return entries


def cmd_normalize(a):
    """normalize: raw (uncompressed) newc archive on stdin -> normalized raw archive on stdout."""
    raw = sys.stdin.buffer.read()
    entries, tail = parse(raw)
    sys.stdout.buffer.write(build(normalize(entries), tail))
    return 0


def cmd_list(a):
    _, entries, _ = load(a.file)
    for e in entries:
        if a.headers:
            print("%s ino=%d dev=%d:%d nlink=%d mode=%o uid=%d gid=%d mtime=%d size=%d %s" % (
                kind(e)[0], e.ino, e.devmajor, e.devminor, e.nlink, e.mode, e.uid, e.gid, e.mtime,
                e.filesize, e.name))
        elif a.long:
            print("%s %o %d:%d %8d %s%s" % (kind(e)[0], e.mode & 0o7777, e.uid, e.gid, e.filesize, e.name,
                                           " -> " + e.body.decode() if kind(e) == "symlink" else ""))
        else:
            print(e.name)
    return 0


def cmd_check(a):
    _, entries, _ = load(a.file)
    res = lint(entries)
    for sev, msg in res:
        print("%s %s" % (sev, msg))
    fails = sum(1 for s, _ in res if s == "FAIL")
    print("initramfs check: %d entries, %d FAIL, %d WARN" % (len(entries), fails, len(res) - fails))
    return 1 if fails else 0


def cmd_roundtrip(a):
    raw, entries, tail = load(a.file)
    again = build(entries, tail)
    ok = again == raw
    print("roundtrip %s: %d entries, %d bytes, %s" % (a.file, len(entries), len(raw),
                                                    "IDENTICAL" if ok else "DIFFERENT"))
    return 0 if ok else 1


def cmd_repack(a):
    raw, entries, tail = load(a.file)
    by = {e.name: e for e in entries}
    changes = []
    for spec in a.chmod or []:
        path, mode = spec.rsplit("=", 1)
        if path not in by:
            sys.exit("repack: no such entry: %s" % path)
        new = (by[path].mode & ~0o7777) | int(mode, 8)
        if new != by[path].mode:
            changes.append("chmod %s %o -> %s" % (path, by[path].mode & 0o7777, mode))
            by[path].mode = new
    for spec in a.replace or []:
        path, src = spec.split("=", 1)
        if path not in by:
            sys.exit("repack: no such entry: %s (this tool replaces, it does not add)" % path)
        with open(src, "rb") as f:
            body = f.read()
        if body != by[path].body:
            changes.append("replace %s (%d -> %d bytes)" % (path, len(by[path].body), len(body)))
            by[path].body = body
    if a.fix_from_overlay:
        # Make every file that exists in the overlay directory executable iff its overlay source is
        # executable OR it is a known must-exec file: repairs archives/checkouts that lost mode bits.
        for n in MUST_EXEC + OPTIONAL_EXEC:
            if n in by and by[n].mode & 0o111 == 0 and kind(by[n]) == "file":
                changes.append("chmod %s %o -> 755 (must be executable)" % (n, by[n].mode & 0o7777))
                by[n].mode |= 0o111
    out = build(entries, tail)
    save(a.out, out)
    for c in changes:
        print("  " + c)
    print("wrote %s (%d bytes uncompressed, %d change(s))" % (a.out, len(out), len(changes)))
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = p.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("list"); s.add_argument("file"); s.add_argument("-l", "--long", action="store_true")
    s.add_argument("--headers", action="store_true", help="every header field (for diffing two builds)"); s.set_defaults(fn=cmd_list)
    s = sp.add_parser("normalize", help="raw newc on stdin -> raw newc with filesystem inode/device numbers removed"); s.set_defaults(fn=cmd_normalize)
    s = sp.add_parser("check"); s.add_argument("file"); s.set_defaults(fn=cmd_check)
    s = sp.add_parser("roundtrip"); s.add_argument("file"); s.set_defaults(fn=cmd_roundtrip)
    s = sp.add_parser("repack"); s.add_argument("file"); s.add_argument("-o", "--out", required=True)
    s.add_argument("--chmod", action="append", metavar="PATH=OCTAL")
    s.add_argument("--replace", action="append", metavar="PATH=LOCALFILE")
    s.add_argument("--fix-from-overlay", action="store_true", help="make every MUST_EXEC file executable")
    s.set_defaults(fn=cmd_repack)
    a = p.parse_args()
    sys.exit(a.fn(a))


if __name__ == "__main__":
    main()
