# Known issues (WrathOS 1.2, updated after CI runs 1–2)

## The committed binaries are older than the source (action: take the CI-built ones)
1. **`init` inside the committed `initramfs.cpio.gz` is the pre-1.2 `wrathinit`.** It still has the bugs fixed in source: `admin=0` grants root; Ctrl-C ignored; lost shutdown signal/zombies at the power menu; empty `nameserver` for `dns=`; DHCP failure reported as "ON". Only `etc/udhcpc.script` (mode) was fixed in that archive. CI rebuilds a correct archive on every run (workflow artifact `wrathos-build`).
2. **The committed `Image` is the 1.1 kernel**: no stack protector, SYN cookies or kernel-stack offset randomization; default hostname string "scratchos". CI-built kernels have the options (resolved config passes the REQUIRE checks). `Image.built-from` records the config hash of the committed Image; `tests/kconfig-check.sh` prints a NOTE while it differs.
3. **The committed `bare/wrath-core.elf` is the old 0.1 build** with the original bugs. `make -C bare clean all` rebuilds it (plain `make` can wrongly consider it up to date after a git checkout, because checkout gives it a fresh timestamp — this bit CI run 1). `tests/bare-test.sh` detects a stale ELF.
4. CI artifacts are the only place the rebuilt binaries exist; they are not committed back. A first attempt to automate publishing them to a branch was blocked by an automatic safety check and has not been retried.

## Verified only on the host, not in a booted guest
5. 1.2 fixes `admin=0` fail-closed parsing, Ctrl-C/signal handling, the shutdown-signal race, `dns=` validation, no-entropy → offline, per-interface redirect hardening. The in-guest selftest does not cover them yet.
6. `core_pattern` hardening does nothing on the current kernel config (CONFIG_COREDUMP is off); harmless defense-in-depth.

## Unverified (never executed)
7. `run.bat` (Windows).
8. Everything on Termux/ARM hardware and on any physical phone. No boot-time or performance numbers exist.
9. The sandbox that wrote 1.2 could not download CI artifacts, so their contents have not been inspected beyond what the CI logs print.

## Build / supply chain
10. No source-hash pinning of the BusyBox and Linux tarballs (set `BUSYBOX_SHA256` / `LINUX_SHA256`; hashes of what was downloaded are recorded in `work/SOURCES.sha256`). Run 1 saw a transient HTTP 429 from the source host recovered by curl's retry; the downloads depend on codeload.github.com.
11. The bare kernel links as a single RWX segment (ld warns). Acceptable for a toy kernel with the MMU off; not for anything real.
12. No LICENSE file yet, and the repository contains GPL binaries (Linux, BusyBox). A license decision and third-party notices are needed before others are told to download it.

## Design limitations (unchanged)
13. `admin` boot arg = root shell (fail-closed parsing: only bare `admin` or `admin=1|on|yes|true`); no verified boot, so whoever controls the command line controls the guest.
14. No MAC (SELinux/Landlock); a single shared uid for sessions.
15. No persistent/encrypted storage, signed updates, rollback, recovery.
16. Kernel lacks cgroups, binderfs, overlayfs, FUSE, netfilter, TUN, DRM: blocks Android compat, per-app network, graphics. `tools/wrath test kconfig` lists these as GAPs (14 tracked, including VMAP_STACK).
17. A `sit0` tunnel device exists (default option); hidden in the privacy report only.
18. wrathinit sets `icmp_echo_ignore_all=1` (deliberate; breaks ping to the guest).
19. With no entropy source, `--net` refuses to enable networking ("staying OFFLINE") instead of using a predictable MAC; hostname falls back to `wrath-000000` with a warning.
20. Termux cannot boot a kernel natively; QEMU there is software emulation, slow.
