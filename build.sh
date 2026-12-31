#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-or-later
# Rebuild everything from source on a Debian/Ubuntu machine or CI runner (needs internet; ~15-30 min).
#   ./build.sh                 full rebuild: BusyBox, kernel, wrathinit, initramfs
#   SKIP_APT=1 ./build.sh      do not run apt-get (toolchain already installed)
#   CLEAN=1 ./build.sh         delete extracted sources and build output first (keeps verified tarballs)
#
# Sources are the official release tarballs listed in sources.sha256. The pinned SHA-256 is mandatory:
# a tarball that does not match is refused (fail closed), a cached tarball is re-hashed on every run, and an
# extracted tree is only reused if it carries the stamp of the exact pinned tarball. To move to a new upstream
# version, change the URL below and the hash in sources.sha256 together (CI job "source-hashes" corroborates
# hashes from several independent hosts).
# Output is deterministic by design: SOURCE_DATE_EPOCH (default 0) fixes file times and the kernel build
# timestamp, user and host. CI job "reproducible" builds twice and compares; see docs/TESTING.md.
set -euo pipefail
# A restrictive builder umask (077) would make directories unreadable for uid 1000 inside the guest.
umask 022
cd "$(dirname "$0")"; ROOT=$PWD; W=$ROOT/work; DL=$W/dl
die() { echo "build.sh: $*" >&2; exit 1; }
if [ -n "${CLEAN:-}" ]; then
  [ -d "$W" ] && find "$W" -mindepth 1 -maxdepth 1 ! -name dl -exec rm -rf {} +
fi
mkdir -p "$W" "$DL"; cd "$W"

if [ -z "${SKIP_APT:-}" ]; then
  SUDO=""; [ "$(id -u)" -ne 0 ] && SUDO=sudo
  $SUDO apt-get update -qq
  $SUDO apt-get install -y gcc gcc-aarch64-linux-gnu make flex bison bc libssl-dev libelf-dev cpio curl python3 xz-utils bzip2 >/dev/null
fi
export ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu-

# Deterministic build inputs. Kbuild stamps "Linux version ... (user@host) ... <date>" into the Image.
export SOURCE_DATE_EPOCH=${SOURCE_DATE_EPOCH:-0}
export KBUILD_BUILD_TIMESTAMP="$(date -u -d "@$SOURCE_DATE_EPOCH" '+%a %b %e %H:%M:%S UTC %Y')"
export KBUILD_BUILD_USER=wrathos KBUILD_BUILD_HOST=wrathos
export TZ=UTC LC_ALL=C

pinned() { awk -v f="$1" '$1 !~ /^#/ && $2 == f { print $1 }' "$ROOT/sources.sha256"; }

# fetch NAME DIR URL...: obtain NAME matching its pinned SHA-256 (trying each URL in turn) and extract it to DIR.
# Downloads go to a .part file and are renamed only after the hash matches, so an interrupted or tampered
# download can never be trusted later.
fetch() {
  local name=$1 dir=$2 want tb got u ok=""; shift 2
  want=$(pinned "$name"); [ -n "$want" ] || die "no pinned SHA-256 for $name in sources.sha256"
  tb=$DL/$name
  if [ -f "$tb" ] && [ "$(sha256sum "$tb" | cut -d' ' -f1)" != "$want" ]; then
    echo "cached $name does not match its pinned hash; discarding it" >&2; rm -f "$tb"
  fi
  if [ ! -f "$tb" ]; then
    for u in "$@"; do
      rm -f "$tb.part"
      if curl -fsSL --connect-timeout 20 --retry 2 --max-time 1500 "$u" -o "$tb.part"; then
        got=$(sha256sum "$tb.part" | cut -d' ' -f1)
        if [ "$got" = "$want" ]; then mv "$tb.part" "$tb"; ok=1; break; fi
        echo "SHA-256 mismatch from $u: got $got, expected $want" >&2
      else
        echo "download failed: $u" >&2
      fi
    done
    rm -f "$tb.part"
    [ -n "$ok" ] || die "could not obtain $name matching its pinned SHA-256"
  fi
  if [ -d "$dir" ] && [ "$(cat "$dir/.wrath-src-sha256" 2>/dev/null)" = "$want" ]; then return 0; fi
  rm -rf "$dir" "$W/.x"; mkdir "$W/.x"
  tar -xf "$tb" -C "$W/.x"
  [ "$(ls "$W/.x" | wc -l)" = 1 ] || die "$name does not unpack to a single top-level directory"
  mv "$W/.x/$(ls "$W/.x")" "$dir"; rm -rf "$W/.x"
  echo "$want" > "$dir/.wrath-src-sha256"
}
quiet() { # quiet LOGFILE cmd...: silent on success, last lines of the log on failure (errors are never swallowed)
  local log=$1; shift; "$@" >"$log" 2>&1 || { echo "FAILED: $*" >&2; tail -n 40 "$log" >&2; exit 1; }
}

# 1. BusyBox (static)
fetch busybox-1.36.1.tar.bz2 busybox-1.36.1 \
  https://sources.buildroot.net/busybox/busybox-1.36.1.tar.bz2 https://busybox.net/downloads/busybox-1.36.1.tar.bz2
( cd busybox-1.36.1
  quiet ../busybox-defconfig.log make defconfig
  sed -i 's/^# CONFIG_STATIC is not set/CONFIG_STATIC=y/;s/^CONFIG_TC=y/# CONFIG_TC is not set/' .config
  yes "" | make oldconfig >../busybox-oldconfig.log 2>&1 || true
  grep -q '^CONFIG_STATIC=y' .config || { echo "BusyBox is not configured static" >&2; exit 1; }
  quiet ../busybox-build.log make -j"$(nproc)"
  quiet ../busybox-links.log make busybox.links )

# 2. Linux kernel
fetch linux-6.6.tar.xz linux-6.6 \
  https://cdn.kernel.org/pub/linux/kernel/v6.x/linux-6.6.tar.xz https://mirrors.edge.kernel.org/pub/linux/kernel/v6.x/linux-6.6.tar.xz \
  https://mirror.csclub.uwaterloo.ca/kernel.org/linux/kernel/v6.x/linux-6.6.tar.xz
( cd linux-6.6; cp "$ROOT/kernel.config" .config; make olddefconfig >/dev/null
  # olddefconfig silently drops options whose dependencies are unmet (that is how STACKPROTECTOR_STRONG
  # vanished once): check the RESOLVED config, not the input.
  cp .config "$W/kernel.resolved.config"
  sh "$ROOT/tests/kconfig-check.sh" "$W/kernel.resolved.config" | grep -E '^(FAIL|GAP)' || true
  sh "$ROOT/tests/kconfig-check.sh" "$W/kernel.resolved.config" >/dev/null || { echo "resolved kernel config fails a REQUIRE check" >&2; exit 1; }
  make -j"$(nproc)" Image )

# 3. wrathinit (PID 1)
aarch64-linux-gnu-gcc -O2 -Wall -Wextra -U_FORTIFY_SOURCE -D_FORTIFY_SOURCE=2 -fstack-protector-strong \
  -static -Wl,-z,relro,-z,now -s "$ROOT/src/wrathinit.c" -o wrathinit

# 3b. wsandbox (experimental; only runs when the user invokes it)
aarch64-linux-gnu-gcc -O2 -Wall -Wextra -Werror -U_FORTIFY_SOURCE -D_FORTIFY_SOURCE=2 -fstack-protector-strong \
  -static -Wl,-z,relro,-z,now -s "$ROOT/src/wsandbox.c" -o wsandbox

# 4. root filesystem + initramfs
rm -rf rootfs; mkdir -p rootfs/{bin,sbin,etc,proc,sys,dev,tmp,run,root,home/user,usr/bin,usr/sbin,var,mnt}
chmod 0700 rootfs/root
cp busybox-1.36.1/busybox rootfs/bin/
( cd rootfs; for a in $(cat ../busybox-1.36.1/busybox.links); do mkdir -p ".$(dirname "$a")"; [ -L ".$a" ] || [ -e ".$a" ] || ln -s /bin/busybox ".$a"; done; rm -f sbin/init )
cp wrathinit rootfs/init; cp -a "$ROOT"/overlay/* rootfs/
cp wsandbox rootfs/bin/wsandbox
# Do not trust the checkout's mode bits (tarballs and Android storage drop them): set them explicitly.
chmod 0755 rootfs/init rootfs/bin/busybox rootfs/bin/selftest rootfs/bin/privacy rootfs/bin/help rootfs/bin/secaudit rootfs/bin/sysinfo rootfs/bin/netdiag rootfs/bin/wsandbox rootfs/bin/xmas rootfs/etc/udhcpc.script
chmod 0644 rootfs/etc/passwd rootfs/etc/group rootfs/etc/profile rootfs/etc/wrath-theme.sh rootfs/etc/motd rootfs/etc/resolv.conf
find rootfs -exec touch -h -d "@$SOURCE_DATE_EPOCH" {} +
# -R 0:0: without it cpio records the BUILDER's uid, and uid 1000 (a typical desktop user) is the
# unprivileged WrathOS user, who would then own /init, /bin/busybox and /etc/passwd.
# cpio also copies the packing machine's st_dev/st_ino into every header, which made the same tree pack
# to different bytes on different CI runners; tools/initramfs.py normalize renumbers them. pipefail is
# on, so a failure of any stage fails the build.
( cd rootfs; find . -print0 | LC_ALL=C sort -z | cpio -o -H newc -0 -R 0:0 --quiet \
    | python3 "$ROOT/tools/initramfs.py" normalize | gzip -9n > "$ROOT/initramfs.cpio.gz" )
python3 "$ROOT/tools/initramfs.py" check "$ROOT/initramfs.cpio.gz"
cp linux-6.6/arch/arm64/boot/Image "$ROOT/Image"
# Record which kernel.config this Image was built from; tests/kconfig-check.sh warns when they differ.
( cd "$ROOT" && sha256sum kernel.config > Image.built-from )

# 5. audit trail: what was built from what, with which tools (compare OUTPUTS.sha256 between two builds)
{ echo "# sha256  tarball  (pinned in sources.sha256, verified before extraction)"
  for n in busybox-1.36.1.tar.bz2 linux-6.6.tar.xz; do echo "$(sha256sum "$DL/$n" | cut -d' ' -f1)  $n"; done; } > "$W/SOURCES.sha256"
{ aarch64-linux-gnu-gcc --version | head -n1; gcc --version | head -n1; ld --version | head -n1
  make --version | head -n1; cpio --version | head -n1; gzip --version | head -n1; python3 --version; } > "$W/TOOLCHAIN.txt"
( cd "$ROOT" && sha256sum Image initramfs.cpio.gz ) > "$W/OUTPUTS.sha256"
echo "Built Image + initramfs.cpio.gz (resolved kernel config: $W/kernel.resolved.config)"
cat "$W/OUTPUTS.sha256"
