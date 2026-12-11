# Known issues (WrathOS 1.2)

## Shipped binaries are older than the source (action: rebuild)
1. **`init` inside `initramfs.cpio.gz` is the pre-1.2 `wrathinit`.** It still has the bugs fixed in source: `admin=0` grants root; Ctrl-C ignored; lost shutdown signal/zombies at the power menu; empty `nameserver` for `dns=`; DHCP failure reported as "ON". Only `etc/udhcpc.script` (mode) was fixed in the shipped archive. Fix: AArch64 build via `build.sh` (no AArch64 toolchain existed where 1.2 was made).
2. **`Image` is the 1.1 kernel**: no stack protector (STACKPROTECTOR/STRONG), no SYN cookies, no kernel-stack offset randomization, default hostname string "scratchos" (overridden at boot, but visible in `strings`). `kernel.config` now asks for these; unverified that they survive `make olddefconfig`. `Image.built-from` records the config hash the Image corresponds to; `tests/kconfig-check.sh` prints a NOTE while they differ.
3. **`bare/wrath-core.elf` is the old build** (banner "WrathOS 0.1", original bugs). Rebuild: `make -C bare` (or `TOOLCHAIN=clang`). `tests/bare-test.sh` detects a stale ELF.

## Unverified (written, never executed)
4. Nothing was booted in 1.2. `tests/boot-test.sh`, `tests/net-test.sh`, `tests/bare-test.sh` need `qemu-system-aarch64`.
5. `build.sh` and `.github/workflows/ci.yml` have never run end to end. No source hashes are pinned (set `BUSYBOX_SHA256` / `LINUX_SHA256`; recorded hashes land in `work/SOURCES.sha256`).
6. `run.bat` (Windows) untested.
7. Host tests ran on x86-64 Linux only; not on Termux/ARM.
8. The `boot-test`/selftest results quoted for 1.1 were not reproduced.

## Design limitations (unchanged)
9. `admin` boot arg = root shell (now fail-closed parsing: only bare `admin` or `admin=1|on|yes|true`); no verified boot, so whoever controls the command line controls the guest.
10. No MAC (SELinux/Landlock); a single shared uid for sessions.
11. No persistent/encrypted storage, signed updates, rollback, recovery.
12. Kernel lacks cgroups, binderfs, overlayfs, FUSE, netfilter, TUN, DRM: blocks Android compat, per-app network, graphics. `tools/wrath test kconfig` lists these as GAPs.
13. A `sit0` tunnel device exists (default option); hidden in the privacy report only.
14. wrathinit sets `icmp_echo_ignore_all=1` (deliberate; breaks ping to the guest).
15. With no entropy source, `--net` now refuses to enable networking ("staying OFFLINE") instead of using a predictable MAC; hostname falls back to `wrath-000000` with a warning.
16. `VMAP_STACK` is not enabled (tracked GAP).
17. Obsolete older files (scratchos*, scratchlinux*) may remain in the owner's downloads folder.
18. Termux cannot boot a kernel natively; QEMU there is software emulation, slow.
