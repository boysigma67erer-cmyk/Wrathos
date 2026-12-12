#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-or-later
# Rebuild everything from source on a Debian/Ubuntu machine or CI runner (needs internet; ~15-30 min).
#   ./build.sh                 full rebuild: BusyBox, kernel, wrathinit, initramfs
#   SKIP_APT=1 ./build.sh      do not run apt-get (toolchain already installed)
#   BUSYBOX_SHA256=... LINUX_SHA256=... ./build.sh   verify the downloaded source tarballs
# Every downloaded tarball's SHA-256 is recorded in work/SOURCES.sha256 so a build can be audited and pinned.
set -euo pipefail
# A restrictive builder umask (077) would make directories unreadable for uid 1000 inside the guest.
umask 022
cd "$(dirname "$0")"; ROOT=$PWD; W=$ROOT/work; mkdir -p "$W"; cd "$W"

if [ -z "${SKIP_APT:-}" ]; then
  SUDO=""; [ "$(id -u)" -ne 0 ] && SUDO=sudo
  $SUDO apt-get update -qq
  $SUDO apt-get install -y gcc gcc-aarch64-linux-gnu make flex bison bc libssl-dev libelf-dev cpio curl python3 >/dev/null
fi
export ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu-

# fetch URL DIR [SHA256]: download to a temp dir and rename only on success, so an interrupted
# download can never leave a half-extracted tree that later runs would silently trust.
fetch() {
  local url=$1 dir=$2 sha=${3:-} tmp
  [ -d "$dir" ] && return 0
  tmp=$(mktemp -d "$W/.dl.XXXXXX")
  curl -fsSL --retry 3 "$url" -o "$tmp/src.tgz"
  local got; got=$(sha256sum "$tmp/src.tgz" | cut -d' ' -f1)
  [ -n "$sha" ] && [ "$got" != "$sha" ] && { echo "SHA-256 mismatch for $url: got $got, expected $sha" >&2; rm -rf "$tmp"; exit 1; }
  echo "$got  $dir  $url" >> "$W/SOURCES.sha256"
  mkdir "$tmp/x"; tar -xzf "$tmp/src.tgz" -C "$tmp/x"
  mv "$tmp/x/$(ls "$tmp/x" | head -n1)" "$dir"; rm -rf "$tmp"
}
quiet() { # quiet LOGFILE cmd...: silent on success, last lines of the log on failure (errors are never swallowed)
  local log=$1; shift; "$@" >"$log" 2>&1 || { echo "FAILED: $*" >&2; tail -n 40 "$log" >&2; exit 1; }
}

# 1. BusyBox (static)
fetch https://codeload.github.com/mirror/busybox/tar.gz/refs/tags/1_36_1 busybox-1_36_1 "${BUSYBOX_SHA256:-}"
( cd busybox-1_36_1
  quiet ../busybox-defconfig.log make defconfig
  sed -i 's/^# CONFIG_STATIC is not set/CONFIG_STATIC=y/;s/^CONFIG_TC=y/# CONFIG_TC is not set/' .config
  yes "" | make oldconfig >../busybox-oldconfig.log 2>&1 || true
  grep -q '^CONFIG_STATIC=y' .config || { echo "BusyBox is not configured static" >&2; exit 1; }
  quiet ../busybox-build.log make -j"$(nproc)"
  quiet ../busybox-links.log make busybox.links )

# 2. Linux kernel
fetch https://codeload.github.com/torvalds/linux/tar.gz/refs/tags/v6.6 linux-6.6 "${LINUX_SHA256:-}"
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

# 4. root filesystem + initramfs
rm -rf rootfs; mkdir -p rootfs/{bin,sbin,etc,proc,sys,dev,tmp,run,root,home/user,usr/bin,usr/sbin,var,mnt}
chmod 0700 rootfs/root
cp busybox-1_36_1/busybox rootfs/bin/
( cd rootfs; for a in $(cat ../busybox-1_36_1/busybox.links); do mkdir -p ".$(dirname "$a")"; [ -L ".$a" ] || [ -e ".$a" ] || ln -s /bin/busybox ".$a"; done; rm -f sbin/init )
cp wrathinit rootfs/init; cp -a "$ROOT"/overlay/* rootfs/
# Do not trust the checkout's mode bits (tarballs and Android storage drop them): set them explicitly.
chmod 0755 rootfs/init rootfs/bin/busybox rootfs/bin/selftest rootfs/bin/privacy rootfs/bin/help rootfs/etc/udhcpc.script
chmod 0644 rootfs/etc/passwd rootfs/etc/group rootfs/etc/profile rootfs/etc/motd rootfs/etc/resolv.conf
find rootfs -exec touch -h -d "@${SOURCE_DATE_EPOCH:-0}" {} +
# -R 0:0: without it cpio records the BUILDER's uid, and uid 1000 (a typical desktop user) is the
# unprivileged WrathOS user, who would then own /init, /bin/busybox and /etc/passwd.
( cd rootfs; find . -print0 | LC_ALL=C sort -z | cpio -o -H newc -0 -R 0:0 --quiet | gzip -9n > "$ROOT/initramfs.cpio.gz" )
python3 "$ROOT/tools/initramfs.py" check "$ROOT/initramfs.cpio.gz"
cp linux-6.6/arch/arm64/boot/Image "$ROOT/Image"
# Record which kernel.config this Image was built from; tests/kconfig-check.sh warns when they differ.
( cd "$ROOT" && sha256sum kernel.config > Image.built-from )
echo "Built Image + initramfs.cpio.gz (resolved kernel config: $W/kernel.resolved.config)"
