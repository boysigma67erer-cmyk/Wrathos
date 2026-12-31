#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-or-later
# Boots WrathOS with --net on QEMU user networking and checks the guest REALLY got an address,
# a default route, the configured DNS, and a random locally-administered MAC.
# (The first networking check this project has had: until now `--net` printed "ON" while udhcpc
#  could not run its non-executable script, so the interface never received an IP.)
# QEMU's built-in DHCP server hands out 10.0.2.15/24, gateway 10.0.2.2.
# Runs with --admin (root shell) so it can also check that udhcpc stays running and renews on SIGUSR1.
cd "$(dirname "$0")/.." || exit 1
S=${WRATH_TIMEOUT_SCALE:-1}
command -v qemu-system-aarch64 >/dev/null || { echo "NET-TEST SKIP: qemu-system-aarch64 not installed"; exit 0; }
LOG=$(mktemp); F=$(mktemp -u); mkfifo "$F"; sh ./run.sh --net --admin < "$F" > "$LOG" 2>&1 & QP=$!; exec 3>"$F"
cleanup(){ rm -f "$F" "$LOG"; }
lines(){ tr -d '\r' < "$LOG"; }
wf(){ for ((i=0;i<${2:-60}*S*2;i++)); do lines | grep -aqE -- "$1" && return 0; kill -0 $QP 2>/dev/null || return 1; sleep 0.5; done; return 1; }
die(){ echo "NET-TEST FAIL: $1"; lines | tail -25; kill $QP 2>/dev/null; cleanup; exit 1; }
pass=0; ok(){ echo "TEST $1 PASS"; pass=$((pass+1)); }

wf '(user|root)@wrath-' 120 || die "no shell prompt"
lines | grep -aq 'DHCP FAILED' && die "wrathinit reported a DHCP failure"
lines | grep -aq '\[net\] ON, random MAC' && ok init-reports-net-on || die "init did not report '[net] ON'"
printf 'ip -4 -o addr show eth0; ip route; cat /etc/resolv.conf; cat /sys/class/net/eth0/address\n' >&3
wf '10\.0\.2\.15/24'          15 && ok eth0-has-dhcp-address  || die "eth0 has no 10.0.2.15/24 (DHCP did not configure it)"
wf '^default via 10\.0\.2\.2' 15 && ok default-route          || die "no default route via 10.0.2.2"
wf '^nameserver 9\.9\.9\.9$'  15 && ok dns-configured         || die "resolv.conf lacks the default nameserver"
wf '^[0-9a-f][26ae](:[0-9a-f]{2}){5}$' 15 && ok mac-locally-administered-unicast || die "eth0 MAC is not a locally administered unicast address"
printf 'ip -6 -o addr show dev eth0; netdiag\n' >&3
wf 'inet6 fe80:'              15 && ok ipv6-link-local-kept-after-dhcp || die "eth0 lost its IPv6 link-local address"
wf '^route +: default via 10\.0\.2\.2 dev eth0' 15 && ok netdiag-route || die "netdiag did not show the default route"
wf '^verdict +: CONFIGURED \(' 15                 && ok netdiag-configured || die "netdiag verdict is not CONFIGURED"
printf 'pidof udhcpc; kill -USR1 $(cat /run/udhcpc.pid); sleep 3; cat /run/udhcpc.events; ip -4 -o addr show eth0\n' >&3
wf '^[0-9]+$' 15                                 && ok dhcp-client-keeps-running || die "udhcpc is not running after the first lease (no renewal possible)"
wf '^[0-9]+ bound 10\.0\.2\.15/24 via 10\.0\.2\.2' 15 && ok dhcp-bound-event    || die "script saw no 'bound' event"
wf '^[0-9]+ renew 10\.0\.2\.15/24 via 10\.0\.2\.2' 15 && ok dhcp-renewal-works  || die "forced renewal (SIGUSR1) produced no 'renew' event"
printf 'exit\n' >&3;  wf 'power off' 20 || die "no power menu"
printf 'p' >&3;       wf 'Shutting down' 20 || die "no shutdown message"
for ((i=0;i<60*S;i++)); do kill -0 $QP 2>/dev/null || break; sleep 0.5; done
kill -0 $QP 2>/dev/null && die "QEMU did not power off"
cleanup
# second boot: dns=off must leave the guest with an address and NO resolver
LOG=$(mktemp); F=$(mktemp -u); mkfifo "$F"; WRATH_APPEND="dns=off" sh ./run.sh --net < "$F" > "$LOG" 2>&1 & QP=$!; exec 3>"$F"
wf '(user|root)@wrath-' 120 || die "dns=off: no shell prompt"
lines | grep -aq 'DNS off' && ok dns-off-reported || die "init did not report 'DNS off'"
printf 'netdiag; grep -c ^nameserver /etc/resolv.conf\n' >&3
wf '^verdict +: CONFIGURED without a resolver' 20 && ok dns-off-no-resolver || die "dns=off still has a resolver, or no address"
wf '^0$' 15 && ok dns-off-resolv-conf-empty || die "resolv.conf has a nameserver line with dns=off"
kill $QP 2>/dev/null; exec 3>&-; cleanup; echo "NET-TEST PASS ($pass checks)"
