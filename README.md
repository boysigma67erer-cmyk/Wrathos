# WrathOS 1.2 (aarch64, experimental)
Linux 6.6 (minimal hardened config) + `wrathinit` (own PID 1, C) + static BusyBox, bootable in QEMU. `bare/` holds a separate from-scratch AArch64 kernel (`wrath-core`).

**Status: a QEMU base-system lab, not a phone OS.** No launcher, apps, update system or hardware support exist. 1.2 is a bug-fix/test release made without QEMU or an AArch64 toolchain: the source is fixed and host-tested, but the shipped `Image`, `init` binary and `wrath-core.elf` still need a rebuild (`build.sh`, or CI). Start with `docs/STATUS.md`, `docs/KNOWN_ISSUES.md`, `docs/ARCHITECTURE.md` (recommends AOSP-first for real phones).

    sh tools/wrath doctor | run | test | audit | device-check | build
    sh tests/host-tests.sh          # everything that runs without QEMU (needs cc, python3; root for the PID-1 suite)

Run with QEMU (Linux/macOS/WSL/Termux, no root): `sh run.sh` (offline), `--net`, `--admin`, `--bare`, `--help`. Exit QEMU: Ctrl+A, X.
Scripts are started with `sh`/`bash` explicitly so a checkout without exec bits works.
