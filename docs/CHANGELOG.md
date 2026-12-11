# Changelog

## 1.2 (2026-12-12) — bug-fix and test-infrastructure release; source-level, NOT rebuilt
Produced in an environment with no QEMU, no AArch64 toolchain and no network: **the shipped `Image`, the `init` binary in the initramfs, and `bare/wrath-core.elf` were not rebuilt.** Only `initramfs.cpio.gz` changed (one mode bit). See STATUS.md for the full matrix.

Fixed (details in STATUS.md):
- wrathinit: `admin=0` gave root (now fail-closed); Ctrl-C ignored; lost shutdown signal and zombies at the power menu (signal-safe wait via `sigsuspend`/`ppoll`); empty `dns=`; predictable MAC/hostname without entropy (now stays offline); redirect/source-route hardening applied per interface; `core_pattern` piped to `/bin/false`; "[net] ON" printed after a DHCP failure; leaked console fd; compiler warnings.
- initramfs: `/etc/udhcpc.script` was not executable (DHCP could never configure an address). Packaging now records uid/gid 0 and explicit modes (`build.sh`), and `tools/initramfs.py check` enforces it.
- kernel.config: stack protector (strong), SYN cookies, kernel-stack offset randomization, hostname string.
- `bare/`: signed numbers in `calc`, strict number parsing, RAM-fs name/leak/OOM bugs, exception vectors with a `fault` command, bounds on `hexdump`/`sleep`, aligned `peek`. Banner now 0.2.
- `run.sh`/`run.bat`: option validation, `--help`, runs without exec bits.

Added:
- `tests/host-tests.sh` (21 steps incl. 27 wrathinit unit checks, 14 PID-1 behaviour tests, 64 bare-logic checks, clang AArch64 cross-build check), `tests/net-test.sh`, `tests/bare-test.sh` (QEMU; written, unrun), stronger `tests/kconfig-check.sh` (derives required config from what `wrathinit` writes to `/proc/sys`), `tools/initramfs.py` (lint, round-trip, repack), `Image.built-from`, `docs/STATUS.md`.
- `build.sh`: strict mode, checksum recording/optional pinning, resolved-config check, reproducible cpio, hardened compile flags (never run).
- Architecture reassessment: AOSP-first recommended (ARCHITECTURE.md), pending owner confirmation.

## 1.1
- Audit; fixed fail-open privilege drop in wrathinit; fixed compiler warnings.
- Added in-guest selftest (22 checks), kconfig checker, event-driven boot test, `tools/wrath` CLI, docs/, CI update. Removed old test.sh.

## 1.0
- Linux 6.6 hardened minimal kernel + wrathinit + BusyBox; renamed from ScratchOS to WrathOS; offline/RAM-only/privacy defaults.

## 0.1
- wrath-core bare-metal AArch64 kernel with UART shell and RAM filesystem.
