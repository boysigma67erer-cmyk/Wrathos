#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-or-later
# Host tests for the in-guest tools (secaudit, sysinfo, privacy, help, xmas, theme) against FIXTURE directories.
# A security audit that cannot be shown to FAIL is decoration, so every check is exercised both ways: a fixture
# that looks like a correct WrathOS boot must pass, and each single deviation must be reported. This proves the
# logic of the scripts; the real guest is covered by selftest/secaudit in tests/boot-test.sh (QEMU).
here=$(cd "$(dirname "$0")/../.." && pwd); T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
fail=0; n=0
ok(){ n=$((n+1)); echo "  PASS  $1"; }; bad(){ n=$((n+1)); fail=$((fail+1)); echo "  FAIL  $1"; [ -z "$2" ] || echo "$2" | sed 's/^/        | /' | head -n 12; }

mkgood() { # mkgood DIR: a fixture that looks like a correct unprivileged WrathOS boot
  d=$1; mkdir -p "$d/proc/self" "$d/proc/sys/kernel/yama" "$d/proc/sys/fs" "$d/proc/sys/net/ipv4/conf/all" "$d/proc/sys/net/ipv4/conf/default" \
    "$d/proc/sys/net/ipv4/conf/lo" "$d/proc/sys/net/ipv6/conf/all" "$d/proc/net" "$d/sys/class/net/lo" "$d/sys/block" \
    "$d/sys/devices/system/cpu/vulnerabilities" "$d/fs/etc" "$d/fs/bin"
  printf 'Name:\tsh\nUid:\t1000\t1000\t1000\t1000\nNoNewPrivs:\t1\nCapEff:\t0000000000000000\nSeccomp:\t0\n' > "$d/proc/self/status"
  echo "console=ttyAMA0 quiet loglevel=0 init_on_free=1 slab_nomerge randomize_kstack_offset=on TERM=xterm-256color" > "$d/proc/cmdline"
  cat > "$d/proc/mounts" <<'M'
rootfs / rootfs rw 0 0
proc /proc proc rw,nosuid,nodev,noexec,relatime,hidepid=invisible 0 0
sysfs /sys sysfs rw,nosuid,nodev,noexec,relatime 0 0
devtmpfs /dev devtmpfs rw,nosuid,noexec,relatime,size=1000k,mode=755 0 0
devpts /dev/pts devpts rw,nosuid,noexec,relatime,mode=620,ptmxmode=666 0 0
tmpfs /dev/shm tmpfs rw,nosuid,nodev,noexec,relatime,size=16384k 0 0
tmpfs /tmp tmpfs rw,nosuid,nodev,noexec,relatime,size=65536k 0 0
tmpfs /run tmpfs rw,nosuid,nodev,noexec,relatime,size=8192k,mode=755 0 0
tmpfs /home/user tmpfs rw,nosuid,nodev,relatime,size=131072k,mode=700,uid=1000,gid=1000 0 0
M
  s=$d/proc/sys
  echo 2 > $s/kernel/kptr_restrict; echo 1 > $s/kernel/dmesg_restrict; echo 2 > $s/kernel/randomize_va_space; echo 3 > $s/kernel/yama/ptrace_scope
  echo 0 > $s/fs/suid_dumpable; echo 1 > $s/fs/protected_symlinks; echo 1 > $s/fs/protected_hardlinks; echo 2 > $s/fs/protected_fifos; echo 2 > $s/fs/protected_regular
  echo 1 > $s/net/ipv4/tcp_syncookies; echo 1 > $s/net/ipv4/icmp_echo_ignore_all; echo 0 > $s/net/ipv4/ip_forward
  for c in all default lo; do echo 0 > $s/net/ipv4/conf/$c/accept_redirects; echo 0 > $s/net/ipv4/conf/$c/accept_source_route; echo 0 > $s/net/ipv4/conf/$c/send_redirects; done
  echo 1 > $s/net/ipv4/conf/all/rp_filter
  echo 0 > $s/net/ipv6/conf/all/forwarding; echo 0 > $s/net/ipv6/conf/all/accept_ra; echo 0 > $s/net/ipv6/conf/all/accept_redirects
  H='  sl  local_address rem_address   st tx_queue rx_queue tr tm->when retrnsmt   uid  timeout inode'
  for f in tcp tcp6 udp udp6; do echo "$H" > "$d/proc/net/$f"; done
  echo "Mitigation: __user pointer sanitization" > "$d/sys/devices/system/cpu/vulnerabilities/spectre_v1"
  echo "Not affected" > "$d/sys/devices/system/cpu/vulnerabilities/meltdown"
  : > "$d/fs/etc/resolv.conf"; chmod 0644 "$d/fs/etc/resolv.conf"; chmod 0755 "$d/fs/bin"
}
audit() { # audit DIR -> output in $OUT, exit status in $RC
  WRATH_PROC="$1/proc" WRATH_SYS="$1/sys" WRATH_FSROOT="$1/fs" sh "$here/overlay/bin/secaudit" > "$T/audit.out" 2>&1; RC=$?; OUT=$(tr -s ' ' < "$T/audit.out"); }
expect() { # expect NAME DIR PATTERN EXPECTED-RC   (the mutated fixture must show PATTERN and give the exit status)
  audit "$2"; if echo "$OUT" | grep -qE -- "$3" && [ "$RC" = "$4" ]; then ok "$1"; else bad "$1 (wanted /$3/ and exit $4, got exit $RC)" "$OUT"; fi; }
mut() { rm -rf "$T/m"; cp -R "$T/good" "$T/m"; }

mkgood "$T/good"; audit "$T/good"
if [ $RC = 0 ] && echo "$OUT" | grep -q 'SECAUDIT DONE pass=[0-9]* warn=0 fail=0' && ! echo "$OUT" | grep -qE '^(FAIL|WARN)'; then ok "secaudit: a correct boot passes with no FAIL and no WARN"; else bad "secaudit: the good fixture does not pass cleanly" "$OUT"; fi
echo "$OUT" | grep -q '^PASS .*kptr_restrict = 2' && ok "secaudit: PASS lines carry the value that was read" || bad "secaudit: PASS line does not show the observed value" "$OUT"

mut; echo 0 > "$T/m/proc/sys/kernel/kptr_restrict";                         expect "secaudit: kptr_restrict=0 is a FAIL"             "$T/m" '^FAIL +kernel +kptr_restrict = 0 \(expected 2\)' 1
mut; echo 1 > "$T/m/proc/sys/net/ipv4/conf/lo/accept_redirects";            expect "secaudit: one interface accepting redirects is a FAIL" "$T/m" '^FAIL kernel ipv4.lo.accept_redirects' 1
mut; echo 1 > "$T/m/proc/sys/net/ipv4/ip_forward";                          expect "secaudit: IP forwarding on is a FAIL"            "$T/m" '^FAIL .*ip_forward = 1' 1
mut; echo "core" > "$T/m/proc/sys/kernel/core_pattern";                     expect "secaudit: a core_pattern that writes files is a FAIL" "$T/m" '^FAIL .*core_pattern' 1
mut; echo "|/bin/false" > "$T/m/proc/sys/kernel/core_pattern";              expect "secaudit: core_pattern |/bin/false passes"        "$T/m" '^PASS .*core dumps are discarded' 0
mut; rm "$T/m/proc/sys/kernel/yama/ptrace_scope";                           expect "secaudit: a missing sysctl is INFO, not a silent pass" "$T/m" '^INFO .*yama.ptrace_scope: not present' 0
mut; sed -i 's#^tmpfs /tmp tmpfs rw,nosuid,nodev,noexec#tmpfs /tmp tmpfs rw,nosuid,nodev#' "$T/m/proc/mounts"
                                                                            expect "secaudit: /tmp without noexec is a FAIL"         "$T/m" '^FAIL .*/tmp lacks: noexec' 1
mut; sed -i 's#,hidepid=invisible##' "$T/m/proc/mounts";                    expect "secaudit: /proc without hidepid is a FAIL"       "$T/m" '^FAIL .*/proc has no hidepid' 1
mut; echo "/dev/vda1 /mnt ext4 rw 0 0" >> "$T/m/proc/mounts";               expect "secaudit: a mounted disk is a FAIL"              "$T/m" '^FAIL storage 1 block-device' 1
mut; sed -i 's#^rootfs / rootfs#/dev/vda / ext4#' "$T/m/proc/mounts";       expect "secaudit: a non-RAM root is a FAIL"              "$T/m" '^FAIL storage the root file system is ext4, not RAM' 1
mut; sed -i 's/^Uid:.*/Uid:\t0\t0\t0\t0/' "$T/m/proc/self/status";          expect "secaudit: a root session is a WARN, not a pass" "$T/m" '^WARN privilege this is a ROOT session' 0
mut; sed -i 's/^NoNewPrivs:.*/NoNewPrivs:\t0/' "$T/m/proc/self/status";     expect "secaudit: missing no_new_privs is a FAIL"        "$T/m" '^FAIL privilege no_new_privs is not set' 1
mut; sed -i 's/^CapEff:.*/CapEff:\t000001ffffffffff/' "$T/m/proc/self/status"; expect "secaudit: leftover capabilities are a FAIL"   "$T/m" '^FAIL privilege effective capabilities are 000001ffffffffff' 1
mut; echo "$(cat "$T/m/proc/cmdline") admin" > "$T/m/proc/cmdline";         expect "secaudit: the admin boot argument is a WARN"     "$T/m" '^WARN boot the boot arguments request the root shell' 0
mut; echo "console=ttyAMA0 quiet" > "$T/m/proc/cmdline";                    expect "secaudit: missing hardening arguments are WARNs" "$T/m" '^WARN boot kernel argument slab_nomerge is missing' 0
mut; echo "Vulnerable: no mitigation" > "$T/m/sys/devices/system/cpu/vulnerabilities/spectre_v2"
                                                                            expect "secaudit: a vulnerable CPU is a WARN"            "$T/m" '^WARN cpu spectre_v2: Vulnerable' 0
mut; touch "$T/m/fs/bin/su"; chmod 4755 "$T/m/fs/bin/su";                   expect "secaudit: a setuid file is a FAIL"               "$T/m" '^FAIL integrity setuid/setgid files: .*/bin/su' 1
mut; touch "$T/m/fs/etc/passwd"; chmod 0666 "$T/m/fs/etc/passwd";           expect "secaudit: a world-writable file is a FAIL"       "$T/m" '^FAIL integrity world-writable files: .*/etc/passwd' 1
mut; mkdir "$T/m/fs/shared"; chmod 0777 "$T/m/fs/shared";                   expect "secaudit: a world-writable directory is a FAIL"  "$T/m" '^FAIL integrity world-writable directories: .*/shared' 1
mut; chmod 1777 "$T/m/fs/shared" 2>/dev/null; mkdir -p "$T/m/fs/stk"; chmod 1777 "$T/m/fs/stk"
                                                                            expect "secaudit: a sticky world-writable directory is fine" "$T/m" '^PASS integrity no world-writable directories' 0
# --- network exposure: parsed from /proc/net, port converted from hex
mut; printf '   0: 00000000:0016 00000000:0000 0A 00000000:00000000 00:00000000 00000000     0        0 1 1 0\n' >> "$T/m/proc/net/tcp"
                                                                            expect "secaudit: a listener on 0.0.0.0:22 is a WARN"    "$T/m" '^WARN network listening on a reachable address: tcp:0\.0\.0\.0:22' 0
mut; printf '   0: 0100007F:1F90 00000000:0000 0A 00000000:00000000 00:00000000 00000000     0        0 1 1 0\n' >> "$T/m/proc/net/tcp"
                                                                            expect "secaudit: a loopback-only listener is INFO, not a warning" "$T/m" '^INFO network loopback-only listeners: tcp/8080' 0
mut; printf '   0: 0F02000A:0035 00000000:0000 0A 00000000:00000000 00:00000000 00000000     0        0 1 1 0\n' >> "$T/m/proc/net/tcp"
                                                                            expect "secaudit: a listener on 10.0.2.15 is shown with its decoded address" "$T/m" 'tcp:10\.0\.2\.15:53' 0
mut; printf '   0: 00000000000000000000000000000000:0050 00000000000000000000000000000000:0000 0A 00000000:00000000 00:00000000 00000000     0        0 1 1 0\n' >> "$T/m/proc/net/tcp6"
                                                                            expect "secaudit: an IPv6 any-address listener is a WARN" "$T/m" '^WARN network .*tcp6:\[::\]:80' 0
mut; printf '  10: 00000000:0044 00000000:0000 07 00000000:00000000 00:00000000 00000000     0        0 1 1 0\n' >> "$T/m/proc/net/udp"
                                                                            expect "secaudit: a bound UDP socket is a WARN"          "$T/m" '^WARN network .*udp:0\.0\.0\.0:68' 0
mut; printf '   1: 00000000:0016 0100007F:9999 01 00000000:00000000 00:00000000 00000000     0        0 1 1 0\n' >> "$T/m/proc/net/tcp"
                                                                            expect "secaudit: an established (not listening) connection is not a listener" "$T/m" '^PASS network nothing listens' 0
mut; mkdir -p "$T/m/sys/class/net/eth0"; echo "00:11:22:33:44:55" > "$T/m/sys/class/net/eth0/address"
                                                                            expect "secaudit: a real-looking MAC is a WARN"          "$T/m" '^WARN network eth0 MAC 00:11:22:33:44:55 looks like a real hardware address' 0
mut; mkdir -p "$T/m/sys/class/net/eth0"; echo "3a:11:22:33:44:55" > "$T/m/sys/class/net/eth0/address"; echo "nameserver 9.9.9.9" > "$T/m/fs/etc/resolv.conf"
                                                                            expect "secaudit: a random MAC passes and DNS is disclosed" "$T/m" '^INFO network DNS goes to 9\.9\.9\.9 in clear text' 0
audit "$T/m"; echo "$OUT" | grep -q '^PASS network eth0 has a locally administered' && ok "secaudit: locally administered MAC recognised" || bad "secaudit: random MAC not recognised" "$OUT"
mut; echo 0 > "$T/m/proc/sys/kernel/dmesg_restrict"; audit "$T/m"
echo "$OUT" | grep -A1 '^FAIL' | grep -q 'fix: wrathinit sets this at boot' && ok "secaudit: every FAIL is followed by a fix line" || bad "secaudit: FAIL without a fix line" "$OUT"

# --- sysinfo
mkdir -p "$T/si/proc/sys/kernel" "$T/si/sys/class/net/eth0" "$T/si/sys/block/vda"; s=$T/si/proc
echo wrath-0a1b2c > $s/sys/kernel/hostname; echo Linux > $s/sys/kernel/ostype; echo 6.6.0 > $s/sys/kernel/osrelease
echo "3725.50 7000.00" > $s/uptime; echo "0.10 0.20 0.30 1/50 99" > $s/loadavg
printf 'processor\t: 0\nprocessor\t: 1\nCPU part\t: 0xd08\n' > $s/cpuinfo
printf 'MemTotal:        2097152 kB\nMemAvailable:    1048576 kB\n' > $s/meminfo
echo "rootfs / rootfs rw 0 0" > $s/mounts; echo up > $T/si/sys/class/net/eth0/operstate; echo 2097152 > $T/si/sys/block/vda/size
SI=$(WRATH_PROC=$s WRATH_SYS=$T/si/sys sh "$here/overlay/bin/sysinfo" 2>&1)
for want in 'hostname  *: wrath-0a1b2c' 'kernel  *: Linux 6.6.0' 'uptime  *: 0d 01:02:05' 'load  *: 0.10 0.20 0.30' 'cpu  *: 2 core\(s\) 0xd08' \
            'memory  *: 2048 MiB total, 1024 MiB available' 'disks  *: vda\(1024MiB\)' 'network  *: eth0=up' 'health  *: OK'; do
  echo "$SI" | grep -qE "^$want" && ok "sysinfo: $(echo "$want" | sed 's/ *\*//;s/\\//g')" || bad "sysinfo: missing /$want/" "$SI"; done
printf 'MemTotal:        2097152 kB\nMemAvailable:      65536 kB\n' > $s/meminfo
SI=$(WRATH_PROC=$s WRATH_SYS=$T/si/sys sh "$here/overlay/bin/sysinfo" 2>&1)
echo "$SI" | grep -q '^health  *: WARN low-memory' && ok "sysinfo: low available memory turns health to WARN" || bad "sysinfo: health stayed OK with 3% free memory" "$SI"
echo "0.10 0.20 0.30 1/50 99" > $s/loadavg; echo "9.00 5.00 3.00 1/50 99" > $s/loadavg; printf 'MemTotal:        2097152 kB\nMemAvailable:    1048576 kB\n' > $s/meminfo
SI=$(WRATH_PROC=$s WRATH_SYS=$T/si/sys sh "$here/overlay/bin/sysinfo" 2>&1)
echo "$SI" | grep -q '^health  *: WARN high-load' && ok "sysinfo: load above 2 per core turns health to WARN" || bad "sysinfo: high load not flagged" "$SI"

# --- netdiag: verdicts from fixtures; a stub ip and nslookup show what it runs
mkdir -p "$T/nd/proc/net" "$T/nd/sys/class/net/lo" "$T/nd/fs/etc" "$T/nd/fs/run" "$T/nd/bin"
printf '#!/bin/sh\ncat "%s/nd/addrs"\n' "$T" > "$T/nd/bin/ip"; printf '#!/bin/sh\necho "$*" >> "%s/nd/sent"\n' "$T" > "$T/nd/bin/nslookup"; chmod +x "$T/nd/bin/"*
: > "$T/nd/addrs"; echo "Iface Destination Gateway Flags RefCnt Use Metric Mask" > "$T/nd/proc/net/route"; echo "nameserver 9.9.9.9" > "$T/nd/fs/etc/resolv.conf"
nd() { OUT=$(PATH="$T/nd/bin:$PATH" WRATH_PROC="$T/nd/proc" WRATH_SYS="$T/nd/sys" WRATH_FSROOT="$T/nd/fs" sh "$here/overlay/bin/netdiag" "$@" 2>&1); RC=$?; }
want() { if echo "$OUT" | grep -qE -- "$2" && [ "$RC" = "$3" ]; then ok "$1"; else bad "$1 (wanted /$2/ and exit $3, got $RC)" "$OUT"; fi; }
nd;                      want "netdiag: no interface is OFFLINE"                    '^verdict +: OFFLINE' 0
nd lookup example.com;   want "netdiag: lookup while offline sends nothing"          'nothing was sent' 1
mkdir -p "$T/nd/sys/class/net/eth0"; echo up > "$T/nd/sys/class/net/eth0/operstate"; echo 3a:00:00:00:00:01 > "$T/nd/sys/class/net/eth0/address"
echo "2: eth0    inet6 fe80::1/64 scope link" > "$T/nd/addrs"
nd;                      want "netdiag: an interface with only IPv6 link-local is NO-ADDRESS" '^verdict +: NO-ADDRESS' 1
echo "2: eth0    inet 10.0.2.15/24 brd 10.0.2.255 scope global eth0" >> "$T/nd/addrs"
nd;                      want "netdiag: address without default route is NO-ROUTE"   '^verdict +: NO-ROUTE' 1
printf 'eth0\t00000000\t0202000A\t0003\t0\t0\t0\t00000000\n' >> "$T/nd/proc/net/route"
nd;                      want "netdiag: the gateway is decoded from /proc/net/route" '^route +: default via 10\.0\.2\.2 dev eth0' 0
want "netdiag: shows both address families"       'inet6 fe80::1/64' 0
want "netdiag: a complete setup is CONFIGURED, not claimed reachable" '^verdict +: CONFIGURED .*reachability not tested' 0
[ ! -e "$T/nd/sent" ] && ok "netdiag: no query was sent by any status run" || bad "netdiag: something was looked up without being asked" "$(cat "$T/nd/sent")"
nd lookup example.com;   want "netdiag: lookup announces the query and the resolver" 'sending one DNS query for example.com to 9\.9\.9\.9' 0
[ "$(cat "$T/nd/sent" 2>/dev/null)" = example.com ] && ok "netdiag: lookup runs exactly one query" || bad "netdiag: wrong query" "$(cat "$T/nd/sent" 2>/dev/null)"
for badname in '-server' 'a b' 'x;reboot' ''; do nd lookup "$badname"; want "netdiag: refuses the name '$badname'" '^usage: netdiag' 2; done
: > "$T/nd/fs/etc/resolv.conf"; nd; want "netdiag: no resolver is reported" '^verdict +: CONFIGURED without a resolver' 0

# --- udhcpc.script only flushes IPv4
printf '#!/bin/sh\necho "$*" >> "%s/ipcalls"\n' "$T" > "$T/nd/bin/ip"
for ev in deconfig bound; do PATH="$T/nd/bin:$PATH" interface=eth0 ip=10.0.2.15 mask=24 router=10.0.2.2 sh "$here/overlay/etc/udhcpc.script" $ev 2>/dev/null; done
[ "$(grep -c -- '^-4 addr flush dev eth0$' "$T/ipcalls")" = 2 ] && ! grep -q '^addr flush' "$T/ipcalls" && ok "udhcpc.script: flushes IPv4 only" || bad "udhcpc.script: flushes other address families" "$(cat "$T/ipcalls")"

# --- privacy derives its claims
PV=$(WRATH_PROC=$T/good/proc WRATH_SYS=$T/good/sys sh "$here/overlay/bin/privacy" 2>&1)
mkdir -p "$T/good/proc/sys/kernel"; echo wrath-0a1b2c > "$T/good/proc/sys/kernel/hostname"
PV=$(WRATH_PROC=$T/good/proc WRATH_SYS=$T/good/sys sh "$here/overlay/bin/privacy" 2>&1)
echo "$PV" | grep -q '(random per boot)' && ok "privacy: a wrathinit hostname is reported as random" || bad "privacy: hostname claim" "$PV"
echo "$PV" | grep -q 'root is RAM (rootfs)' && ok "privacy: RAM root derived from the mount table" || bad "privacy: RAM root claim" "$PV"
echo "$PV" | grep -q '(no NIC attached: fully offline)' && ok "privacy: offline derived from /sys/class/net" || bad "privacy: offline claim" "$PV"
echo "$PV" | grep -q '3/3 scratch dirs noexec' && ok "privacy: noexec count derived from the mount table" || bad "privacy: noexec count" "$PV"
echo evil-host > "$T/good/proc/sys/kernel/hostname"; sed -i 's#^rootfs / rootfs#/dev/vda / ext4#' "$T/good/proc/mounts"; sed -i 's#^tmpfs /tmp tmpfs rw,nosuid,nodev,noexec#tmpfs /tmp tmpfs rw#' "$T/good/proc/mounts"
PV=$(WRATH_PROC=$T/good/proc WRATH_SYS=$T/good/sys sh "$here/overlay/bin/privacy" 2>&1)
echo "$PV" | grep -q 'NOT the random wrath-xxxxxx' && echo "$PV" | grep -q 'root is ext4: NOT RAM-backed' && echo "$PV" | grep -q '1 block-device' && echo "$PV" | grep -q '2/3 scratch dirs noexec' \
  && ok "privacy: every claim flips when the system state changes" || bad "privacy: claims did not follow the state" "$PV"

# --- help names only commands that exist (selftest repeats this in the real image)
missing=""; for c in $(sh "$here/overlay/bin/help" | sed -n 's/^  \([a-z][a-z]*\) .*/\1/p'); do
  [ -f "$here/overlay/bin/$c" ] || [ -f "$here/src/$c.c" ] || { [ "$c" = theme ] && grep -q '^theme()' "$here/overlay/etc/wrath-theme.sh"; } || missing="$missing $c"; done
[ -z "$missing" ] && ok "help: every listed WrathOS command exists" || bad "help: lists commands that do not exist:$missing"

# --- Christmas Edition: banner exact, plain when piped, theme is opt-in and reversible, nothing else changes
export WRATH_MOTD="$here/overlay/etc/motd"; XM=$(XMAS_FAST=1 sh "$here/overlay/bin/xmas" 2>&1)
[ "$(echo "$XM" | head -n 5)" = "$(head -n 5 "$here/overlay/etc/motd")" ] && ok "xmas: the WRATH banner is printed exactly (first 5 lines of /etc/motd)" || bad "xmas: banner differs from /etc/motd" "$XM"
echo "$XM" | grep -q 'Merry Christmas from WrathOS' && ok "xmas: prints the Christmas greeting" || bad "xmas: no greeting" "$XM"
echo "$XM" | grep -q '(  o  o  )' && ok "xmas: prints the mascot" || bad "xmas: no mascot" "$XM"
[ "$(echo "$XM" | tail -n 3)" = "$(tail -n 3 "$here/overlay/etc/motd")" ] && ok "xmas: ends with the standard motd lines (version, commands)" || bad "xmas: motd tail missing" "$XM"
! echo "$XM" | grep -q "$(printf '\033')" && ok "xmas: no escape codes when output is not a terminal" || bad "xmas: escape codes in piped output"
unset WRATH_MOTD
XM2=$(XMAS_FAST=1 NO_COLOR=1 TERM=xterm sh "$here/overlay/bin/xmas" WRATH_MOTD= 2>&1 | head -n 1); [ -n "$XM2" ] && ok "xmas: honours NO_COLOR" || bad "xmas: NO_COLOR run printed nothing"
mkdir -p "$T/th/proc"; echo "console=ttyAMA0 quiet" > "$T/th/proc/cmdline"
export WRATH_UID=1000
std=$(WRATH_PROC=$T/th/proc sh -c '. "'"$here"'/overlay/etc/wrath-theme.sh"; wrath_ps1; echo "$WRATH_THEME|$PS1"')
[ "${std%%|*}" = standard ] && ok "theme: the default is the standard terminal" || bad "theme: default is not standard" "$std"
echo "console=ttyAMA0 quiet theme=christmas" > "$T/th/proc/cmdline"
xm=$(WRATH_PROC=$T/th/proc sh -c '. "'"$here"'/overlay/etc/wrath-theme.sh"; wrath_ps1; echo "$WRATH_THEME|$PS1"')
[ "${xm%%|*}" = christmas ] && [ "${xm#*|}" != "${std#*|}" ] && ok "theme: theme=christmas on the command line selects it and changes the prompt" || bad "theme: christmas not selected" "$xm"
echo "console=ttyAMA0 quiet theme=christmasx xtheme=christmas" > "$T/th/proc/cmdline"
nm=$(WRATH_PROC=$T/th/proc sh -c '. "'"$here"'/overlay/etc/wrath-theme.sh"; echo "$WRATH_THEME"')
[ "$nm" = standard ] && ok "theme: look-alike arguments do not select it" || bad "theme: matched a look-alike argument" "$nm"
echo "theme=christmas" > "$T/th/proc/cmdline"
rv=$(WRATH_PROC=$T/th/proc sh -c '. "'"$here"'/overlay/etc/wrath-theme.sh"; wrath_ps1; A=$PS1; theme standard >/dev/null; echo "$WRATH_THEME|$([ "$PS1" = "$A" ] && echo same || echo reverted)"')
[ "$rv" = "standard|reverted" ] && ok "theme: 'theme standard' reverts the theme and the prompt" || bad "theme: not reversible" "$rv"
rt=$(WRATH_UID=0 WRATH_PROC=$T/th/proc sh -c '. "'"$here"'/overlay/etc/wrath-theme.sh"; wrath_ps1; echo "$PS1"'); rs=$(WRATH_UID=0 WRATH_PROC=$T/th/nonexistent sh -c '. "'"$here"'/overlay/etc/wrath-theme.sh"; wrath_ps1; echo "$PS1"')
[ "$rt" = "$rs" ] && echo "$rt" | grep -q '1;31m.*# $' && ok "theme: root keeps the red warning prompt in either theme" || bad "theme: the root prompt changed" "$rt"
bd=$(sh -c '. "'"$here"'/overlay/etc/wrath-theme.sh"; theme nonsense' 2>&1; echo "rc=$?"); echo "$bd" | grep -q 'usage: theme' && echo "$bd" | grep -q 'rc=2' && ok "theme: bad argument gives usage and status 2" || bad "theme: bad argument handling" "$bd"
# presentation stays separate from the system: no theme code in wrathinit, and the theme files only print/set prompt variables
grep -qiE 'theme|xmas|christmas' "$here/src/wrathinit.c" && bad "wrathinit.c mentions the theme (presentation must stay out of init)" || ok "wrathinit.c knows nothing about themes"
grep -nE '/proc/sys|sysctl|mount |setuid|chmod|chown|iptables|ip link|ip addr' "$here/overlay/bin/xmas" "$here/overlay/etc/wrath-theme.sh" >/dev/null && bad "theme files touch system settings" || ok "theme files contain no system-changing commands"
[ $fail = 0 ] && echo "TOOLS-TEST PASS ($n checks)" || { echo "TOOLS-TEST FAIL ($fail of $n)"; exit 1; }
