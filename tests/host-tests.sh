#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-or-later
# Host-side tests: everything that can run WITHOUT QEMU. Needs only a C compiler and python3;
# the PID-1 suite additionally needs root + `unshare` and is SKIPPED (loudly) without them.
# Nothing here modifies the host: logic is compiled against shims, PID-1 runs in a throw-away pid namespace.
#   usage: sh tests/host-tests.sh          exit 0 = no failures (SKIPs are listed, never counted as passes)
R=$(cd "$(dirname "$0")/.." && pwd); cd "$R" || exit 1
W=$(mktemp -d "${TMPDIR:-/tmp}/wrath-host.XXXXXX") || exit 1
trap 'rm -rf "$W"' EXIT INT TERM
CC=${CC:-$(command -v cc || command -v gcc || command -v clang)}
NPASS=0; NFAIL=0; NSKIP=0; SKIPPED=""
pass(){ NPASS=$((NPASS+1)); echo "  PASS  $1"; }
fail(){ NFAIL=$((NFAIL+1)); echo "  FAIL  $1"; [ -n "$2" ] && printf '%s\n' "$2" | sed 's/^/        /' | tail -25; }
skip(){ NSKIP=$((NSKIP+1)); SKIPPED="$SKIPPED
  - $1: $2"; echo "  SKIP  $1  ($2)"; }
# step NAME CMD...  - run, capture output, PASS/FAIL on exit status
step(){ n=$1; shift; out=$("$@" 2>&1); if [ $? -eq 0 ]; then pass "$n"; else fail "$n" "$out"; fi; }

echo "== WrathOS host tests ($(uname -sm), cc=${CC:-none}) =="

# 1. syntax of every script (no .pyc is written into the tree)
for f in run.sh tools/wrath tests/kconfig-check.sh overlay/etc/udhcpc.script overlay/bin/*; do
  head -1 "$f" | grep -q 'bash' && sh_=bash || sh_=sh
  case "$(head -1 "$f")" in "#!"*) ;; *) continue;; esac
  step "syntax $f" "$sh_" -n "$f"; done
for f in build.sh tests/boot-test.sh tests/net-test.sh tests/bare-test.sh tests/build-fetch-test.sh tests/admin-test.sh; do step "syntax $f" bash -n "$f"; done
if command -v python3 >/dev/null 2>&1; then
  for f in tools/initramfs.py tools/elfcheck.py tests/host/test_wrathinit.py tests/host/test_initramfs.py; do
    step "syntax $f" python3 -c "import ast,sys; ast.parse(open(sys.argv[1]).read(), sys.argv[1])" "$f"; done
else skip "python3 tools" "python3 not installed"; fi

# 2. the shipped initramfs: lint (ownership, setuid, world-writable, required executables) and byte-exact round-trip
if command -v python3 >/dev/null 2>&1; then
  step "initramfs lint"       python3 -B tools/initramfs.py check initramfs.cpio.gz
  step "initramfs round-trip" python3 -B tools/initramfs.py roundtrip initramfs.cpio.gz
  step "initramfs normalizer (8 tests)" python3 -B tests/host/test_initramfs.py
else skip "initramfs lint" "python3 not installed"; fi

# 3. kernel config checks (static: reads kernel.config, never builds)
step "kernel.config checks" sh tests/kconfig-check.sh
step "device registry: evidence gate (19 tests) and matrix in sync" sh -c 'python3 -B tests/host/test_devices.py && python3 -B tools/devices.py check'
step "build.sh source pinning (hash mismatch, mirrors, cache, stale tree)" bash tests/build-fetch-test.sh
step "run.sh options against a stub qemu (typos refused, WRATH_APPEND validated)" sh tests/run-sh-test.sh
step "in-guest tools on fixture trees (secaudit pass+fail cases, sysinfo, privacy, help, Christmas theme)" sh tests/host/test_tools.sh
step "VERSION, /etc/motd, wrathinit and tools/wrath agree on the version" sh -c 'v=$(cat VERSION); grep -q "WrathOS $v" overlay/etc/motd && grep -q "WrathOS $v" src/wrathinit.c && grep -q "$v" tools/wrath'
step "every overlay script is valid POSIX sh syntax" sh -c 'for f in overlay/bin/* overlay/etc/profile overlay/etc/wrath-theme.sh overlay/etc/udhcpc.script; do sh -n "$f" || { echo "syntax error: $f"; exit 1; }; done'
step "every overlay/bin script is executable in git (build.sh also sets modes)" sh -c 'for f in overlay/bin/*; do [ -x "$f" ] || { echo "not executable: $f"; exit 1; }; done'
step "build.sh installs every overlay/bin script with mode 0755" sh -c 'for f in overlay/bin/*; do grep -q "rootfs/bin/${f##*/}" build.sh || { echo "build.sh does not chmod ${f##*/}"; exit 1; }; done'
step "CI runs every in-guest test script" sh -c 'for f in tests/boot-test.sh tests/admin-test.sh tests/net-test.sh tests/theme-test.sh tests/bare-test.sh; do grep -q "$f" .github/workflows/ci.yml || { echo "ci.yml does not run $f"; exit 1; }; done'


# wsandbox: warning-free build, then behaviour tests against this host's kernel (exit 77 = no Landlock here)
if [ -z "$CC" ]; then skip "wsandbox tests" "no C compiler"
elif out=$("$CC" -std=gnu11 -O2 -Wall -Wextra -Wshadow -Wconversion -Werror -o "$W/wsandbox" src/wsandbox.c 2>&1); then
  pass "wsandbox.c builds warning-free"
  out=$(sh tests/host/test_wsandbox.sh "$W/wsandbox" 2>&1); case $? in
    0) pass "wsandbox behaviour: file, socket, descriptor and process restrictions";; 77) skip "wsandbox behaviour" "$out";; *) fail "wsandbox behaviour" "$out";; esac
else fail "wsandbox.c builds warning-free" "$out"; fi

# 4. wrathinit: -Werror build, then unit tests against the REAL src/wrathinit.c
if [ -z "$CC" ]; then skip "wrathinit tests" "no C compiler"; skip "bare unit tests" "no C compiler"
else
  step "wrathinit.c builds warning-free (-Wall -Wextra -Wshadow -Wconversion -Werror)" \
    "$CC" -std=gnu11 -fsyntax-only -Wall -Wextra -Wshadow -Wconversion -Werror src/wrathinit.c
  if command -v clang >/dev/null 2>&1; then
    step "clang static analyzer: src/wrathinit.c (warnings are errors)" clang --analyze -Xanalyzer -analyzer-werror -std=gnu11 -o /dev/null src/wrathinit.c
    step "clang static analyzer: bare/wlib.h (via the unit harness)" clang --analyze -Xanalyzer -analyzer-werror -std=gnu11 -o /dev/null tests/host/unit_bare.c
  else skip "clang static analyzer" "clang not installed"; fi
  if "$CC" -O1 -g -w -o "$W/unit_wrathinit" tests/host/unit_wrathinit.c 2>"$W/cc.err"; then
    mkdir "$W/scratch"; out=$("$W/unit_wrathinit" "$W/scratch" 2>&1); rc=$?
    np=$(printf '%s\n' "$out" | grep -c ' PASS'); nf=$(printf '%s\n' "$out" | grep -c ' FAIL')
    if [ $rc -eq 0 ] && [ "$nf" -eq 0 ]; then pass "wrathinit unit tests ($np checks)"; else fail "wrathinit unit tests ($np pass, $nf fail)" "$(printf '%s\n' "$out" | grep FAIL)"; fi
  else fail "wrathinit unit tests: compile" "$(cat "$W/cc.err")"; fi

  # 5. bare-metal kernel logic (bare/wlib.h), strict flags
  if "$CC" -O1 -g -Wall -Wextra -Wshadow -Wconversion -Werror -o "$W/unit_bare" tests/host/unit_bare.c 2>"$W/cc.err"; then
    out=$("$W/unit_bare" 2>&1); rc=$?
    np=$(printf '%s\n' "$out" | grep -c ' PASS'); nf=$(printf '%s\n' "$out" | grep -c ' FAIL')
    if [ $rc -eq 0 ] && [ "$nf" -eq 0 ] && [ "$np" -gt 0 ]; then pass "bare wlib.h unit tests ($np checks)"; else fail "bare wlib.h unit tests ($np pass, $nf fail)" "$(printf '%s\n' "$out" | grep FAIL)"; fi
  else fail "bare unit tests: compile" "$(cat "$W/cc.err")"; fi
fi

# 6. bare kernel cross-compile check (only when an AArch64 toolchain exists; this compiles, it does not boot)
if command -v clang >/dev/null 2>&1 && command -v ld.lld >/dev/null 2>&1 && command -v llvm-objcopy >/dev/null 2>&1 \
   && clang -print-targets 2>/dev/null | grep -q aarch64; then
  mkdir "$W/cc" && cp -R bare tools "$W/cc/" && step "bare kernel cross-builds + ELF layout check (clang, aarch64, -Werror)" \
    make -C "$W/cc/bare" TOOLCHAIN=clang EXTRA=-Werror wrath-core.elf
elif command -v aarch64-linux-gnu-gcc >/dev/null 2>&1; then
  mkdir "$W/cc" && cp -R bare tools "$W/cc/" && step "bare kernel cross-builds + ELF layout check (gcc, aarch64)" make -C "$W/cc/bare" EXTRA="-Werror -fno-tree-loop-distribute-patterns" wrath-core.elf
else skip "bare kernel cross-build" "no aarch64 clang/lld or aarch64-linux-gnu-gcc"; fi

# 6b. elfcheck must itself detect overlapping segments (regression test for the broken-link.ld incident)
if command -v python3 >/dev/null 2>&1; then
  python3 - "$W" <<'PYEOF' && pass "elfcheck rejects overlapping/RWX segments and accepts a sane layout" || fail "elfcheck self-test"
import struct, subprocess, sys, os
w = sys.argv[1]
def mk(path, segs, entry):
    ph = b"".join(struct.pack("<IIQQQQQQ", 1, fl, 0, va, va, fsz, msz, 0x1000) for fl, va, fsz, msz in segs)
    hdr = b"\x7fELF" + bytes([2, 1, 1, 0]) + bytes(8) + struct.pack("<HHIQQQIHHHHHH", 2, 183, 1, entry, 64, 0, 0, 64, 56, len(segs), 0, 0, 0)
    open(path, "wb").write(hdr + ph + bytes(0x10000))
good = os.path.join(w, "good.elf"); bad = os.path.join(w, "bad.elf"); rwx = os.path.join(w, "rwx.elf")
mk(good, [(5, 0x40080000, 0x100, 0x100), (6, 0x40081000, 0, 0x200)], 0x40080000)
mk(bad,  [(5, 0x40080000, 0x100, 0x3000), (6, 0x40080000, 0x24, 0x5000)], 0x40080000)   # the 1.2 incident layout
mk(rwx,  [(7, 0x40080000, 0x100, 0x100)], 0x40080000)
run = lambda f: subprocess.run([sys.executable, "-B", "tools/elfcheck.py", f], capture_output=True).returncode
assert run(good) == 0 and run(bad) == 1 and run(rwx) == 1, (run(good), run(bad), run(rwx))
PYEOF
fi

# 7. PID-1 behaviour of the real wrathinit main loop (signals, zombies, admin parsing, ...) in a pid namespace
if [ "$(id -u)" != 0 ]; then skip "wrathinit PID-1 suite" "not root (needs unshare --pid)"
elif ! command -v unshare >/dev/null 2>&1; then skip "wrathinit PID-1 suite" "unshare not installed"
elif ! unshare --fork --pid --mount-proc --kill-child true >/dev/null 2>&1; then skip "wrathinit PID-1 suite" "pid namespaces not permitted here (container/sandbox?)"
elif ! command -v python3 >/dev/null 2>&1; then skip "wrathinit PID-1 suite" "python3 not installed"
else
  out=$(PYTHONDONTWRITEBYTECODE=1 python3 -B tests/host/test_wrathinit.py 2>&1); rc=$?
  if [ $rc -eq 0 ]; then pass "wrathinit PID-1 suite ($(printf '%s\n' "$out" | sed -n 's/^Ran \([0-9]*\) tests.*/\1/p') tests)"; else fail "wrathinit PID-1 suite" "$out"; fi
fi

echo "== $NPASS passed, $NFAIL failed, $NSKIP skipped =="
[ $NSKIP -gt 0 ] && printf 'SKIPPED (not run, therefore NOT evidence of anything):%s\n' "$SKIPPED"
echo "NOT covered by any host test: booting the kernel/initramfs (QEMU), networking, the bare-metal ELF on QEMU, build.sh, CI. See docs/TESTING.md."
[ $NFAIL -eq 0 ]
