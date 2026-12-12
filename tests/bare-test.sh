#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-or-later
# Boots the bare-metal kernel (wrath-core) in QEMU and drives its shell. usage: bare-test.sh [ELF]
# Build it first:  make -C bare            (or: make -C bare TOOLCHAIN=clang)
# The ELF shipped in the repo may predate bare/kernel.c; this test says so instead of failing mysteriously.
cd "$(dirname "$0")/.." || exit 1
ELF=${1:-bare/wrath-core.elf}; S=${WRATH_TIMEOUT_SCALE:-1}
command -v qemu-system-aarch64 >/dev/null || { echo "BARE-TEST SKIP: qemu-system-aarch64 not installed"; exit 0; }
LOG=$(mktemp); F=$(mktemp -u); mkfifo "$F"
qemu-system-aarch64 -M virt -cpu cortex-a72 -m 256 -nographic -kernel "$ELF" < "$F" > "$LOG" 2>&1 & QP=$!; exec 3>"$F"
cleanup(){ rm -f "$F" "$LOG"; }
lines(){ tr -d '\r' < "$LOG"; }
wl(){ for ((i=0;i<${2:-10}*S*2;i++)); do lines | grep -aqxE -- "$1" && return 0; kill -0 $QP 2>/dev/null || return 1; sleep 0.5; done; return 1; }   # whole-line match
die(){ echo "BARE-TEST FAIL: $1"; lines | tail -20; kill $QP 2>/dev/null; cleanup; exit 1; }
send(){ printf '%s\n' "$1" >&3; }
pass=0; ok(){ echo "TEST $1 PASS"; pass=$((pass+1)); }
expect(){ # expect NAME COMMAND REGEX  - send COMMAND, wait for a whole output line matching REGEX
  send "$2"; if wl "$3" 10; then ok "$1"; else die "$1: no line matching /$3/ after '$2'"; fi; }

for ((i=0;i<20*S*2;i++)); do lines | grep -aq 'WrathOS 0\.2' && break; kill -0 $QP 2>/dev/null || break; sleep 0.5; done
lines | grep -aq 'WrathOS 0\.2' || die "banner 'WrathOS 0.2' not found. Is $ELF stale (built from the old kernel.c)? Rebuild: make -C bare"
ok banner
expect calc-negative         'calc -5 + 3'                        '-2'
expect calc-div-by-zero      'calc 7 / 0'                         'division by zero'
expect calc-overflow         'calc 9223372036854775807 + 1'       'overflow'
expect calc-rejects-junk     'calc 12abc + 1'                     'bad number'
send 'write notes hello world'
expect fs-roundtrip          'cat notes'                          'hello world'
expect fs-long-name-rejected 'write abcdefghijklmnopqrstuvwx x'   'bad file name \(1\.\.23 characters\)'
expect peek-unaligned-refused 'peek 0x40000001'                   'peek needs an 8-byte aligned address'
expect peek-aligned          'peek 0x40080000'                    '0x[0-9a-f]{16}'
# An unmapped address may or may not fault under QEMU; either way the shell must still be alive afterwards.
send 'peek 0x10000000'
expect survives-bad-peek     'calc 40 + 2'                        '42'
# `fault` raises a real CPU exception (brk #0): exercises the vector table in boot.S.
send 'fault'
if wl '.*recovered; back at the prompt' 10; then ok exception-reported-and-recovered; else die "exception handler did not report/recover"; fi
lines | grep -aq 'ESR=0x' || die "fault report has no ESR"
expect shell-alive-after-fault 'calc 6 * 7'                       '42'
expect fs-survives-fault     'cat notes'                          'hello world'
send 'poweroff'
for ((i=0;i<20*S*2;i++)); do kill -0 $QP 2>/dev/null || break; sleep 0.5; done
kill -0 $QP 2>/dev/null && die "QEMU did not power off (PSCI SYSTEM_OFF)"
ok poweroff
cleanup; echo "BARE-TEST PASS ($pass checks)"
