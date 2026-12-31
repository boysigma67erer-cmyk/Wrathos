# WrathOS 1.3-dev (aarch64, experimental)
Linux 6.6 (minimal hardened config) + `wrathinit` (own PID 1, C) + static BusyBox, bootable in QEMU. `bare/` holds a separate from-scratch AArch64 kernel (`wrath-core`).

**Status: a QEMU base-system lab, not a phone OS.** No launcher, apps, update system or hardware support exist. 1.2 is a bug-fix/test release: GitHub Actions rebuilds everything from source and boots it in QEMU (selftest, networking, bare kernel). The `Image` and the `init` inside `initramfs.cpio.gz` committed here are still the old builds; take the CI artifact (`wrathos-build`) or run `build.sh`. Start with `docs/STATUS.md`, `docs/KNOWN_ISSUES.md`, `docs/ARCHITECTURE.md` (recommends AOSP-first for real phones).

    sh tools/wrath doctor | run | test | audit | device-check | build
    sh tests/host-tests.sh          # everything that runs without QEMU (needs cc, python3; root for the PID-1 suite)

Run with QEMU (Linux/macOS/WSL/Termux, no root): `sh run.sh` (offline), `--net`, `--admin`, `--bare`, `--christmas`, `--help`. Exit QEMU: Ctrl+A, X.
Scripts are started with `sh`/`bash` explicitly so a checkout without exec bits works.

## New in 1.3-dev (branch `dev/1.3-m1`, pull request #1; CI green, see `docs/STATUS.md`)
In the guest: `secaudit` (checks the running system against the hardening, with a fix hint per failure), `sysinfo` (hardware, memory, load, health), `privacy` (derived, not asserted), `help`, `theme`. **Christmas Edition** (opt-in, presentation only): `sh run.sh --christmas` or `theme christmas` shows the unchanged WRATH banner, an original Santa-hat mascot, a greeting and light snowfall; `theme standard` goes back. Kernel hardening: heap freelist randomisation/hardening, virtually mapped stacks, KPTI, SW PAN, E0PD (present in the CI-built kernel; see `docs/AUDIT_1.3.md`). Also: a launcher bug that let `TERM` inject boot arguments, DNS/command-line/`w_split` fixes. Plan and classification: `docs/FEATURE_PLAN.md`; other architectures: `docs/MULTIARCH.md` (research only).

**Milestone 2 (networking and privacy):** `netdiag`; boot with `dns=off` for no resolver (`WRATH_APPEND="dns=off" sh run.sh --net`); a mistyped `dns=` no longer falls back to a public resolver.

**Milestone 3:** `wsandbox` (experimental) runs a program with fewer rights, e.g. `wsandbox --rw /tmp/work sh`. It is not a container: read `docs/design/SANDBOX.md`. Recovery and package manager are designs only (`docs/design/`).

## WrathOS Obsidian (Android-compatible, multi-device direction: planning only)
No Android image exists yet. What builds today and what cannot: `WRATHOS_BUILD_READINESS.md`. Feasibility, architecture proposal and device-support strategy: `docs/platform/`. Device registry and the evidence rule for "supported": `devices/`, `docs/DEVICE_COMPATIBILITY.md`.

## WrathAI (local AI assistant, prototype)
`wrathai/` runs a real open-weight model locally through llama.cpp: `python3 -m wrathai doctor | models | ask | chat | bench`. No cloud, no telemetry. CI-verified on x86-64 with Qwen3-1.7B (real streamed answers, multi-turn memory, loopback-only server); **not yet run on ARM64 or a phone.** Docs: `docs/wrathai/` (start with `WRATHAI_ARCHITECTURE.md`, `WRATHAI_BUILD_GUIDE.md`, `WRATHAI_KNOWN_ISSUES.md`).

## License
WrathOS original code: GPL-2.0-or-later ([LICENSE](LICENSE)). It ships with Linux (GPL-2.0-only) and BusyBox (GPL-2.0-only); see [NOTICE.md](NOTICE.md) for third-party notices and where the corresponding source is. Copyright holder wording needs the owner's confirmation (NOTICE.md).
