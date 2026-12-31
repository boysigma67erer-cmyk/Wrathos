#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-or-later
# Behaviour tests for src/wsandbox.c against the HOST kernel. Every "blocked" case is paired with the same action
# succeeding without the sandbox (or with the permission granted), so a test cannot pass because the action was
# impossible anyway. Exit 77 = skipped (no Landlock ABI 3 here); the QEMU guest selftest is then the only evidence.
#   usage: test_wsandbox.sh /path/to/built/wsandbox
B=$1; [ -x "$B" ] || { echo "usage: $0 <wsandbox binary>"; exit 2; }
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT; chmod 755 "$T"; cp "$B" "$T/ws"; mkdir "$T/rw" "$T/ro" "$T/secret"
echo s > "$T/secret/f"; echo r > "$T/ro/f"
# the sandbox refuses root: run as nobody when the test itself runs as root
if [ "$(id -u)" = 0 ]; then
  command -v setpriv >/dev/null || { echo "WSANDBOX-TEST SKIP: running as root without setpriv"; exit 77; }
  chmod 777 "$T/rw" "$T/secret" "$T/ro"; chmod 666 "$T/secret/f" "$T/ro/f"; U="setpriv --reuid=65534 --regid=65534 --clear-groups"
  R=$("$T/ws" true 2>&1); if [ $? = 125 ] && echo "$R" | grep -q 'refusing to run as root'; then echo "  PASS  refuses to run as root"; else echo "  FAIL  ran as root: $R"; exit 1; fi
else U=""; fi
$U "$T/ws" true 2> "$T/err"; rc=$?
if [ $rc = 125 ] && grep -qE 'no Landlock|ABI 3' "$T/err"; then echo "WSANDBOX-TEST SKIP: $(cat "$T/err")"; exit 77; fi
fail=0; n=0
t() { n=$((n+1)); name=$1; want=$2; shift 2; $U "$@" >/dev/null 2>&1; rc=$?
  if { [ "$want" = ok ] && [ $rc = 0 ]; } || { [ "$want" = no ] && [ $rc != 0 ]; }; then echo "  PASS  $name"; else echo "  FAIL  $name (exit $rc)"; fail=$((fail+1)); fi; }
W="$T/ws"; SB="$T/ws --max-procs 0"   # a developer account may already have more than 128 processes
t "runs a program"                      ok $SB true
t "control: read without sandbox"       ok cat "$T/secret/f"
t "blocks reading an ungranted file"    no $SB cat "$T/secret/f"
t "--ro grants reading"                 ok $SB --ro "$T/ro" cat "$T/ro/f"
t "--ro does not grant writing"         no $SB --ro "$T/ro" sh -c "echo x > '$T/ro/new'"
t "control: write without sandbox"      ok sh -c "echo x > '$T/rw/a'"
t "blocks writing an ungranted dir"     no $SB sh -c "echo x > '$T/rw/b'"
t "--rw grants writing"                 ok $SB --rw "$T/rw" sh -c "echo x > '$T/rw/c' && cat '$T/rw/c' && rm '$T/rw/c'"
t "--rw does not grant executing"       no $SB --rw "$T/rw" sh -c "cp /bin/true '$T/rw/t' && '$T/rw/t'"
t "a missing --rw path fails closed"    no $SB --rw "$T/nope" true
t "unknown option is refused"           no $SB --bogus true
t "control: forking without a limit"    ok $SB sh -c '/bin/true; /bin/true'
t "--max-procs stops further forks"     no "$W" --max-procs 1 sh -c '/bin/true; /bin/true'
t "--max-procs rejects a non-number"    no "$W" --max-procs -1 true
t "missing program is exit 127"         ok sh -c "$SB /nonexistent; [ \$? = 127 ]"
if command -v python3 >/dev/null 2>&1; then
  S='import socket; socket.socket(socket.AF_INET, socket.SOCK_DGRAM)'
  t "control: socket without sandbox"   ok python3 -c "$S"
  t "blocks creating a socket"          no $SB python3 -c "$S"
  t "--allow-net permits a socket"      ok $SB --allow-net python3 -c "$S"
  t "control: inherited fd is readable"   ok python3 -c "import os,subprocess,sys; fd=os.open('$T/secret/f',os.O_RDONLY); sys.exit(subprocess.run(['sh','-c','cat <&%d' % fd],pass_fds=(fd,),capture_output=True).returncode if fd<10 else 1)"
  t "closes inherited descriptors"      ok python3 -c "import os,subprocess,sys; fd=os.open('$T/secret/f',os.O_RDONLY); os.set_inheritable(fd,True); r=subprocess.run(['$W','--max-procs','0','sh','-c','cat <&%d' % fd],pass_fds=(fd,),capture_output=True); sys.exit(0 if r.returncode else 1)"
fi
[ $fail = 0 ] && echo "WSANDBOX-TEST PASS ($n checks)" || { echo "WSANDBOX-TEST FAIL ($fail of $n)"; exit 1; }
