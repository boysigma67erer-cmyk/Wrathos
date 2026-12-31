#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-or-later
# Checks a kernel config (default: kernel.config). Output lines start with:
#   PASS / FAIL  REQUIRE_* checks; any FAIL makes the script exit non-zero.
#   GAP          known missing target (see docs/KNOWN_ISSUES.md): reported, never hidden, never fatal.
#   INFO / WARN  context. WARN is not fatal either, but means the check itself needs attention.
# usage: kconfig-check.sh [CONFIG]      (CONFIG may be the RESOLVED .config after `make olddefconfig`)
cd "$(dirname "$0")/.." || exit 2
C=${1:-kernel.config}; fail=0
[ -r "$C" ] || { echo "FAIL cannot read $C"; exit 2; }
has(){ grep -q "^CONFIG_$1=[ym]" "$C"; }

for o in RANDOMIZE_BASE STRICT_KERNEL_RWX HARDENED_USERCOPY FORTIFY_SOURCE INIT_ON_ALLOC_DEFAULT_ON SECURITY_YAMA SECCOMP \
         ARM64_PTR_AUTH ARM64_BTI SHMEM TMPFS PROC_SYSCTL STACKPROTECTOR STACKPROTECTOR_STRONG SYN_COOKIES RANDOMIZE_KSTACK_OFFSET \
         VMAP_STACK SLAB_FREELIST_RANDOM SLAB_FREELIST_HARDENED UNMAP_KERNEL_AT_EL0 RODATA_FULL_DEFAULT_ENABLED ARM64_SW_TTBR0_PAN ARM64_E0PD LIST_HARDENED BUG_ON_DATA_CORRUPTION SECURITY_LANDLOCK SECCOMP_FILTER; do
  if has $o; then echo "PASS require-y $o"; else echo "FAIL require-y $o"; fail=1; fi; done
# SLUB_TINY removes freelist randomisation/hardening; SLAB_MERGE_DEFAULT would make slab_nomerge a launcher-only
# protection; LEGACY_TIOCSTI lets a process inject keystrokes into another one's terminal (1.3 audit, KRN-1..3).
for o in MODULES KALLSYMS DEVMEM MAGIC_SYSRQ DEBUG_FS PROC_KCORE BPF_SYSCALL USER_NS SLUB_TINY SLAB_MERGE_DEFAULT LEGACY_TIOCSTI; do
  if has $o; then echo "FAIL require-n $o"; fail=1; else echo "PASS require-n $o"; fi; done
for o in SECURITY_SELINUX DM_CRYPT DM_VERITY ANDROID_BINDER_IPC ANDROID_BINDERFS CGROUPS FUSE_FS OVERLAY_FS \
         NETFILTER TUN DRM ARM64_MTE; do
  has $o && echo "PASS target $o" || echo "GAP  target $o (not enabled)"; done

# ---- Hardening that silently does nothing -------------------------------------------------
# Writing to a sysctl whose kernel option is off just fails (init ignores the error), so the
# "hardening" is absent while every other check stays green. Derive the sysctls wrathinit.c writes
# and require the option that creates each one.
backing(){ case $1 in
  /proc/sys/kernel/kptr_restrict|/proc/sys/kernel/dmesg_restrict) echo PRINTK;;
  /proc/sys/kernel/yama/ptrace_scope)                              echo SECURITY_YAMA;;
  /proc/sys/kernel/core_pattern)                                   echo COREDUMP:optional;;
  /proc/sys/kernel/perf_event_paranoid)                            echo PERF_EVENTS:optional;;
  /proc/sys/net/ipv4/tcp_syncookies)                               echo SYN_COOKIES;;
  /proc/sys/net/ipv4/*)                                            echo INET;;
  /proc/sys/net/ipv6/*)                                            echo IPV6:optional;;
  /proc/sys/kernel/randomize_va_space|/proc/sys/fs/*)              echo -;;
  *)                                                               echo '?';;
esac; }
for p in $(grep -o '"/proc/sys/[^"]*"' src/wrathinit.c | tr -d '"' | sort -u); do
  b=$(backing "$p"); opt=${b%%:*}
  case $b in
    -)   echo "PASS sysctl $p (always present)";;
    '?') echo "WARN sysctl $p has no config mapping in tests/kconfig-check.sh (add one)";;
    *:optional) if has "$opt"; then echo "PASS sysctl $p (CONFIG_$opt=y)"; else echo "INFO sysctl $p absent: CONFIG_$opt is off, so there is nothing to harden"; fi;;
    *)   if has "$opt"; then echo "PASS sysctl $p (CONFIG_$opt)"; else echo "FAIL sysctl $p is a silent no-op: CONFIG_$opt is off"; fail=1; fi;;
  esac
done
# kernel parameters the launchers pass that only work if the option exists
for pair in randomize_kstack_offset:RANDOMIZE_KSTACK_OFFSET; do
  k=${pair%%:*}; o=${pair##*:}
  if grep -q "$k" run.sh run.bat 2>/dev/null; then
    if has $o; then echo "PASS cmdline $k (CONFIG_$o)"; else echo "FAIL cmdline $k is ignored: CONFIG_$o is off"; fail=1; fi; fi; done
# a Yama sysctl needs Yama in the active LSM list too
if has SECURITY_YAMA; then grep -q '^CONFIG_LSM=.*yama' "$C" && echo "PASS lsm yama in CONFIG_LSM" || { echo "FAIL yama not in CONFIG_LSM"; fail=1; }; fi

# ---- Is the shipped Image built from this config? ------------------------------------------
# The Image does not embed its config (IKCONFIG is off). Image.built-from records the hash of the
# kernel.config it was built from; build.sh refreshes it. A mismatch is a NOTE, not a failure.
if [ "$C" = kernel.config ] && [ -r Image.built-from ] && command -v sha256sum >/dev/null 2>&1; then
  want=$(cut -d' ' -f1 Image.built-from); got=$(sha256sum kernel.config | cut -d' ' -f1)
  if [ "$want" = "$got" ]; then echo "INFO shipped Image was built from this kernel.config"
  else echo "NOTE kernel.config has changed since the shipped Image was built: the Image does NOT yet contain these changes (rebuild: ./build.sh or the CI artifact)"; fi
fi
exit $fail
