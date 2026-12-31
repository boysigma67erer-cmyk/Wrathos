#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-or-later
# Boots WrathOS in QEMU, runs the in-guest selftest, checks clean power-off. Event-driven (no fixed sleeps).
# WRATH_TIMEOUT_SCALE=3 stretches every timeout (software emulation on a phone is slow).
cd "$(dirname "$0")/.." || exit 1
S=${WRATH_TIMEOUT_SCALE:-1}
LOG=$(mktemp); F=$(mktemp -u); mkfifo "$F"; sh ./run.sh < "$F" > "$LOG" 2>&1 & QP=$!; exec 3>"$F"
cleanup(){ rm -f "$F" "$LOG"; }
wf(){ for ((i=0;i<${2:-60}*S*2;i++)); do grep -aq "$1" "$LOG" && return 0; kill -0 $QP 2>/dev/null || return 1; sleep 0.5; done; return 1; }
die(){ echo "BOOT-TEST FAIL: $1"; tr -d '\r' < "$LOG" | tail -25; kill $QP 2>/dev/null; cleanup; exit 1; }
wf 'user@wrath-' 120 || die "no shell prompt"
printf 'selftest\n' >&3;  wf 'SELFTEST DONE' 90 || die "selftest did not finish"
# the live audit as the unprivileged user: its lines go into the CI log, so a failing protection is visible there
printf 'secaudit; echo SECAUDIT-RC=$?\n' >&3;  wf '^SECAUDIT-RC=[0-9]' 60 || die "secaudit did not finish"
printf 'exit\n' >&3;      wf 'power off' 20    || die "no power menu"
printf 'p' >&3;           wf 'Shutting down' 20 || die "no shutdown message"
for i in $(seq $((60*S))); do kill -0 $QP 2>/dev/null || break; sleep 0.5; done
kill -0 $QP 2>/dev/null && die "QEMU did not power off"
tr -d '\r' < "$LOG" | grep -aE '^(PASS|WARN|FAIL|INFO) |^SECAUDIT' ; tr -d '\r' < "$LOG" | grep -a '^TEST ' ; R=$(tr -d '\r' < "$LOG" | grep -a '^SELFTEST DONE'); echo "$R"; cleanup
case "$R" in *"fail=0") echo "BOOT-TEST PASS";; *) echo "BOOT-TEST FAIL: selftest failures"; exit 1;; esac
