# Changelog

## 1.3-dev (branch `dev/1.3-m3`, milestone 3): experimental sandbox and design documents
- `wsandbox` (experimental, only runs when invoked): Landlock file restrictions, seccomp (no sockets by default), closed descriptors, process limit; refuses root, fails closed.
- Kernel: `SECURITY_LANDLOCK` and `SECURITY_PATH` enabled (REQUIRE check added).
- Design only: `docs/design/RECOVERY.md`, `docs/design/PACKAGE_MANAGER.md`.

## 1.3-dev (branch `dev/1.3-m2`, milestone 2): networking and privacy
- `dns=off` (new); a non-empty invalid `dns=` now configures no resolver instead of 9.9.9.9 (behaviour change, AUD-08).
- `netdiag`: read-only network state and verdict; queries only with `netdiag lookup <name>`.
- DHCP script flushes IPv4 only (IPv6 link-local survives); console EOF backs off instead of respawning every second.
- Correction: `DEBUG_LIST` finding retracted (`LIST_HARDENED` already provides the checks; now a REQUIRE check).

## 1.3-dev (2026-12-24, branch `dev/1.3-m1`, milestone 1) — audit fixes, Security Center, Christmas Edition
Audit ledger with evidence per finding: `docs/AUDIT_1.3.md`. Plan: `docs/FEATURE_PLAN.md`.
- Fixed (each with a test that failed before): `run.sh` let `$TERM` inject kernel arguments such as `admin`; `valid_dns` accepted garbage; `cmdline` buffer 1024 cut late arguments; wrath-core `w_split` merged tokens; version strings disagreed (`VERSION` file + test).
- Kernel (`kernel.config`, REQUIRE checks added; present in the resolved config and the guest boots, CI run `51605652727`): `SLUB_TINY` off + `SLAB_FREELIST_RANDOM/HARDENED`, `SLAB_MERGE_DEFAULT` off, `LEGACY_TIOCSTI` off, `VMAP_STACK`, `UNMAP_KERNEL_AT_EL0`, `ARM64_SW_TTBR0_PAN`, `ARM64_E0PD`, `RODATA_FULL_DEFAULT_ENABLED`.
- New in-guest tools: `secaudit`, `sysinfo`; `privacy` rewritten to derive its claims; `help` corrected; `selftest` extended (tool presence, `secaudit` fail=0, help names exist, theme is presentation-only).
- Christmas Edition: `theme=christmas` / `run.sh --christmas` / `theme christmas`; opt-in, reversible, banner unchanged, no effect on security settings (`tests/theme-test.sh` in CI).
- Tests: `tests/host/test_tools.sh` (63 fixture checks), version/syntax/exec-bit/CI-coverage steps in `tests/host-tests.sh`, `tests/theme-test.sh`; `tests/boot-test.sh` prints the live audit. `tools/initramfs.py` lint accepts the new tools as optional-but-executable.

## Unreleased (2026-12-13) — build integrity and WrathAI 0.1.0
- `build.sh`: official BusyBox/Linux tarballs, SHA-256 pins in `sources.sha256` are mandatory (fail closed), cached tarballs re-hashed, extracted trees reused only with the matching stamp, deterministic inputs, toolchain and output hashes recorded in `work/`. CI job `reproducible` shows two clean builds on one runner are identical, but `initramfs.cpio.gz` differed between runners (cpio embedded inode/device numbers); `build.sh` now normalizes them (`tools/initramfs.py normalize`, 8 unit tests) and the new CI job `cross-job-reproducibility` compares across runners (run `49063745206`: identical).
- Obsidian groundwork (no Android build exists yet): `WRATHOS_BUILD_READINESS.md` (what builds, what cannot, evidence); `docs/platform/` (feasibility study, architecture proposal, device-support strategy for a multi-device AOSP-based platform; AOSP-first is a recommendation, unvalidated); device registry `devices/*.json` + `tools/devices.py` (a device cannot be marked supported without dated boot, hardware, OTA and recovery evidence; the matrix in `docs/DEVICE_COMPATIBILITY.md` is generated); `platform-probe` workflow (read-only: runner resources, AOSP manifest reachability, `repo init` without sync).
- WrathAI: llama-server always runs with a random per-session API key (0600 file, never on the command line); real-server CI check that requests without it get HTTP 401; integration checks 17, unit tests 45; also passed on an ARM64 runner.
- `tools/wrath test all` now includes net and bare; un-runnable tests are SKIPPED, `--strict` fails on skips.
- WrathAI 0.1.0 (`wrathai/`, `docs/wrathai/`, `.github/workflows/wrathai.yml`): local assistant on llama.cpp (commit e43fe3b) and Qwen3-1.7B Q4_K_M. Real inference verified in CI.

## 1.2 (2026-12-12) — bug-fix, test-infrastructure and licensing release
Written in a sandbox with no QEMU/AArch64 toolchain, then verified by GitHub Actions (rebuild from source, QEMU boot 22/22, networking, bare-kernel tests; run ids in STATUS.md). **The committed `Image` and the `init` inside `initramfs.cpio.gz` are still the old binaries**; CI-built ones are workflow artifacts. See STATUS.md.

Added after the first CI runs:
- Mandatory mount failures (`/proc`, `/sys`, `/dev`, `/tmp`, `/home/user`) are now fatal (power off with a message) instead of a printed line (3 regression tests).
- DHCP: udhcpc no longer runs with `-q`, so the lease is renewed; the hook script is idempotent (no flush on renew) and logs events to `/run/udhcpc.events`; net-test covers daemon persistence and a forced renewal.
- `bare/`: fixed a broken `link.ld` change (orphan build-id note overlapped `.text`; QEMU refused to load it); `tools/elfcheck.py` now checks program headers in the Makefile, host tests and CI. Committed ELF replaced. Separate R-X / R-- / RW- segments kept (no RWX).
- CI: every test step is mandatory (a failing bare-kernel test had been hidden behind a green run by `continue-on-error`); committed bare ELF is booted before rebuild; `source-hashes` job corroborates upstream tarball checksums.
- License: GPL-2.0-or-later, `LICENSE`, `NOTICE.md`, SPDX headers, CONTRIBUTING, security policy, issue/PR templates.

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
