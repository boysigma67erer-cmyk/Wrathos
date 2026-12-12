#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Sanity-check the program headers of a bare-metal AArch64 ELF (stdlib only).

Catches the class of linker-script bugs that QEMU reports only as "ROM regions are overlapping"
(or that silently corrupt a kernel): overlapping PT_LOAD segments, a segment that is both writable
and executable, an entry point outside an executable segment, filesz > memsz.

usage: elfcheck.py FILE.elf [--allow-rwx]      exit 0 = OK, 1 = problem, 2 = not a usable ELF
"""
import struct
import sys

PT_LOAD, PF_X, PF_W, PF_R = 1, 1, 2, 4


def parse(path):
    with open(path, "rb") as f:
        d = f.read()
    if d[:4] != b"\x7fELF" or d[4] != 2 or d[5] != 1:
        raise ValueError("not a little-endian ELF64 file")
    (_t, machine, _v, entry, phoff, _sh, _fl, _eh, phentsize, phnum) = struct.unpack_from("<HHIQQQIHHH", d, 16)
    if machine != 183:
        raise ValueError(f"e_machine={machine}, expected 183 (AArch64)")
    segs = []
    for i in range(phnum):
        p_type, p_flags, p_off, p_va, p_pa, p_filesz, p_memsz, p_align = struct.unpack_from("<IIQQQQQQ", d, phoff + i * phentsize)
        if p_type == PT_LOAD:
            segs.append(dict(i=i, flags=p_flags, off=p_off, va=p_va, pa=p_pa, filesz=p_filesz, memsz=p_memsz, align=p_align))
    return entry, segs, len(d)


def check(path, allow_rwx=False):
    problems = []
    entry, segs, size = parse(path)
    if not segs:
        problems.append("no PT_LOAD segments")
    for s in segs:
        fl = ("R" if s["flags"] & PF_R else "-") + ("W" if s["flags"] & PF_W else "-") + ("X" if s["flags"] & PF_X else "-")
        s["fl"] = fl
        print(f"  LOAD #{s['i']} {fl} pa=0x{s['pa']:x}-0x{s['pa'] + s['memsz']:x} file={s['filesz']:#x} mem={s['memsz']:#x}")
        if s["filesz"] > s["memsz"]:
            problems.append(f"segment {s['i']}: filesz > memsz")
        if s["off"] + s["filesz"] > size:
            problems.append(f"segment {s['i']}: extends past end of file")
        if fl == "RWX" and not allow_rwx:
            problems.append(f"segment {s['i']} is writable and executable")
    live = sorted((s for s in segs if s["memsz"]), key=lambda s: s["pa"])
    for a, b in zip(live, live[1:]):
        if a["pa"] + a["memsz"] > b["pa"]:
            problems.append(f"segments {a['i']} and {b['i']} overlap in memory "
                            f"(0x{b['pa']:x} < 0x{a['pa'] + a['memsz']:x})")
    if not any(s["flags"] & PF_X and s["va"] <= entry < s["va"] + s["memsz"] for s in segs):
        problems.append(f"entry point 0x{entry:x} is not inside an executable segment")
    print(f"  entry=0x{entry:x}, {len(segs)} PT_LOAD segments")
    return problems


def main(argv):
    args = [a for a in argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        print(__doc__)
        return 2
    try:
        problems = check(args[0], "--allow-rwx" in argv)
    except (OSError, ValueError, struct.error) as e:
        print(f"elfcheck: {args[0]}: {e}")
        return 2
    for p in problems:
        print("  FAIL", p)
    print("ELFCHECK", "FAIL" if problems else "OK", args[0])
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
