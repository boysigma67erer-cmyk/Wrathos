#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-or-later
# In-guest test of the Christmas Edition. It is a presentation layer, so the test proves two things:
#   1. it is opt-in and reversible: the default boot shows no Christmas text, "theme=christmas" (run.sh --christmas)
#      shows the greeting and the unchanged WRATH banner, and "theme standard" switches back;
#   2. it changes nothing else: in BOTH boots the shell is uid 1000, the hostname is random, the selftest passes
#      (every sysctl/mount/no_new_privs check) and the live audit reports fail=0.
# Needs qemu-system-aarch64 and the rebuilt Image/initramfs. WRATH_TIMEOUT_SCALE stretches timeouts.
cd "$(dirname "$0")/.." || exit 1
S=${WRATH_TIMEOUT_SCALE:-1}; fail=0
BANNER1=$(head -n 1 overlay/etc/motd)
boot() {   # boot "<kernel args>" -> $OUT holds the console log (CR removed); the guest is powered off afterwards
  local LOG F QP i; LOG=$(mktemp); F=$(mktemp -u); mkfifo "$F"
  WRATH_APPEND="$1" sh ./run.sh < "$F" > "$LOG" 2>&1 & QP=$!; exec 5>"$F"
  w() { for ((i=0;i<${2:-60}*S*2;i++)); do grep -aq "$1" "$LOG" && return 0; kill -0 $QP 2>/dev/null || return 1; sleep 0.5; done; return 1; }
  if w '@wrath-' 120; then
    printf 'echo UID=$(id -u) THEME=$WRATH_THEME HOST=$(hostname)\n' >&5; w '^UID=[0-9]* THEME=' 30
    printf 'selftest\n' >&5;                                  w 'SELFTEST DONE' 90
    printf 'secaudit | grep -a SECAUDIT\n' >&5;               w 'SECAUDIT DONE' 60
    printf 'theme standard\n' >&5;                            w 'theme: standard' 20
    printf 'echo AFTER=$WRATH_THEME\n' >&5;                   w '^AFTER=' 20
    printf 'exit\n' >&5; sleep 1; printf 'p' >&5
    for ((i=0;i<40*S*2;i++)); do kill -0 $QP 2>/dev/null || break; sleep 0.5; done
  fi
  OUT=$(tr -d '\r' < "$LOG"); kill $QP 2>/dev/null; exec 5>&-; rm -f "$F" "$LOG"
}
chk() { if eval "$2"; then echo "TEST $1 PASS"; else echo "TEST $1 FAIL"; fail=$((fail+1)); fi; }
has() { printf '%s\n' "$OUT" | grep -aq -- "$1"; }
common() {   # the same safety facts must hold in both themes
  chk "$1-uid-1000"            "has '^UID=1000 '"
  chk "$1-random-hostname"     "has 'HOST=wrath-[0-9a-f]\{6\}'"
  chk "$1-selftest-passes"     "has '^SELFTEST DONE pass=[0-9]* fail=0'"
  chk "$1-audit-no-fail"       "has '^SECAUDIT DONE pass=[0-9]* warn=[0-9]* fail=0'"
}
boot ""
chk "default-no-christmas-text"  "! has 'Merry Christmas'"
chk "default-theme-standard"     "has 'THEME=standard'"
chk "default-banner-printed"     "printf '%s\n' \"\$OUT\" | grep -aqF -- '$BANNER1'"
common default
boot "theme=christmas"
chk "christmas-greeting"         "has 'Merry Christmas from WrathOS!'"
chk "christmas-banner-unchanged" "printf '%s\n' \"\$OUT\" | grep -aqF -- '$BANNER1'"
chk "christmas-theme-selected"   "has 'THEME=christmas'"
chk "christmas-reversible"       "has '^AFTER=standard'"
common christmas
[ $fail -eq 0 ] && echo "THEME-TEST PASS" || { echo "THEME-TEST FAIL ($fail)"; printf '%s\n' "$OUT" | tail -25; exit 1; }
