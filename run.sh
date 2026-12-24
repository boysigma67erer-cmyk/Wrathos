#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-or-later
# WrathOS launcher. Works on Linux/macOS/WSL and Android Termux (no root). Start with: sh run.sh [options]
#   sh run.sh            Linux, fully offline (default, most private)
#   sh run.sh --net      Linux with NAT'd network (random MAC, DNS 9.9.9.9)
#   sh run.sh --admin    root shell instead of unprivileged user
#   sh run.sh --christmas  Christmas Edition terminal theme (presentation only; changes nothing else)
#   sh run.sh --bare     tiny from-scratch AArch64 kernel (no Linux)
# Environment: MEM=<MiB of guest RAM, default 512>.  WRATH_APPEND="args" adds kernel arguments (testing; letters, digits, _ = , . - only).
# Exit QEMU: Ctrl+A then X.  Everything is RAM-only; nothing is saved.
SELF=$(cd "$(dirname "$0")" && pwd)/$(basename "$0")
cd "$(dirname "$SELF")" || exit 1
usage(){ awk 'NR>1 && /^#/ { sub(/^# ?/, ""); print; next } NR>1 { exit }' "$SELF"; }
command -v qemu-system-aarch64 >/dev/null || {
  if [ -d /data/data/com.termux ]; then pkg install -y qemu-system-aarch64-headless
  else echo "Install qemu-system-aarch64 (apt/brew/winget install qemu)"; exit 1; fi; }
NIC="-nic none"; X=""; MEM=${MEM:-512}
case $MEM in ''|*[!0-9]*) echo "MEM must be a number of MiB, got '$MEM'"; exit 2;; esac
case ${WRATH_APPEND:-} in *[!A-Za-z0-9_=,.\ -]*) echo "WRATH_APPEND may only contain letters, digits and _ = , . - and spaces" >&2; exit 2;; esac
[ -n "${WRATH_APPEND:-}" ] && X="$X $WRATH_APPEND"
# TERM comes from the caller's environment and is pasted into the kernel command line, where a space-separated
# word is a separate argument ("xterm admin" would boot a root shell). Accept only a plain terminal name.
T=${TERM:-xterm-256color}
case $T in ''|*[!A-Za-z0-9_.+-]*) T=xterm-256color;; esac
# Parse every option before starting anything, so a typo can never silently change the security posture.
for a in "$@"; do case $a in
  --net) NIC="-nic user"; X="$X net=on";;
  --admin) X="$X admin";;
  --christmas) X="$X theme=christmas";;
  --bare) BARE=1;;
  -h|--help) usage; exit 0;;
  *) echo "unknown option: $a" >&2; usage >&2; exit 2;;
esac; done
[ -n "$BARE" ] && exec qemu-system-aarch64 -M virt -cpu cortex-a72 -m 256 -nographic -kernel bare/wrath-core.elf
exec qemu-system-aarch64 -M virt,gic-version=3 -cpu cortex-a72 -m "$MEM" -nographic $NIC \
  -kernel Image -initrd initramfs.cpio.gz \
  -append "console=ttyAMA0 quiet loglevel=0 init_on_free=1 slab_nomerge randomize_kstack_offset=on TERM=$T$X"
