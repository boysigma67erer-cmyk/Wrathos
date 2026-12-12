#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-or-later
# In-guest regression test for the root-shell decision ("admin" boot argument), the P0 bug of the original 1.1
# (admin=0 granted root). Boots the real Image + initramfs several times under QEMU and checks the uid of the shell.
# Needs qemu-system-aarch64 and a rebuilt Image/initramfs (CI builds them first). WRATH_TIMEOUT_SCALE stretches timeouts.
cd "$(dirname "$0")/.." || exit 1
S=${WRATH_TIMEOUT_SCALE:-1}; fail=0
boot() {   # boot "<kernel args>" -> sets UIDLINE / BANNER ; powers the guest off afterwards
  local LOG F QP; LOG=$(mktemp); F=$(mktemp -u); mkfifo "$F"
  WRATH_APPEND="$1" sh ./run.sh < "$F" > "$LOG" 2>&1 & QP=$!; exec 4>"$F"
  local i ok=""
  for ((i=0;i<120*S*2;i++)); do grep -aq '@wrath-' "$LOG" && { ok=1; break; }; kill -0 $QP 2>/dev/null || break; sleep 0.5; done
  if [ -z "$ok" ]; then UIDLINE="no shell prompt"; BANNER=""; else
    printf 'echo UID=$(id -u)\n' >&4
    for ((i=0;i<30*S*2;i++)); do grep -aEq '^UID=[0-9]+' "$LOG" && break; sleep 0.5; done
    UIDLINE=$(tr -d '\r' < "$LOG" | grep -aoE '^UID=[0-9]+' | head -1)
    BANNER=$(tr -d '\r' < "$LOG" | grep -ao '\[user\] [A-Za-z]*' | head -1)
    printf 'exit\n' >&4; sleep 1; printf 'p' >&4
    for ((i=0;i<40*S*2;i++)); do kill -0 $QP 2>/dev/null || break; sleep 0.5; done
  fi
  kill $QP 2>/dev/null; exec 4>&-; rm -f "$F" "$LOG"
}
check() {  # check "<kernel args>" <expected uid> <expected banner word>
  boot "$1"
  if [ "$UIDLINE" = "UID=$2" ] && [ "$BANNER" = "[user] $3" ]; then echo "TEST admin-arg '$1' -> uid $2 ($3) PASS"
  else echo "TEST admin-arg '$1' FAIL: got '$UIDLINE' / '$BANNER', expected UID=$2 / [user] $3"; fail=$((fail+1)); fi
}
check ""            1000 unprivileged
check "admin=0"     1000 unprivileged
check "admin=off"   1000 unprivileged
check "admin=maybe" 1000 unprivileged
check "adminx"      1000 unprivileged
check "admin"          0 ADMIN
check "admin=1"        0 ADMIN
[ $fail = 0 ] && echo "ADMIN-TEST PASS (7 boots)" || { echo "ADMIN-TEST FAIL ($fail of 7)"; exit 1; }
