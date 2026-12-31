# Roadmap (status is honest; see STATUS.md for per-component classes)

Phases: 1 Audit — DONE (1.1, extended 1.2). 2 Architecture — AOSP-first RECOMMENDED, awaiting owner confirmation (ARCHITECTURE.md). 3 Core system — PARTIAL (QEMU boot lab, init, rootfs). 4 Mobile UI — not started. 5 Privacy/Security — PARTIAL (hardening + host tests; no permissions/encryption). 6 Apps/compat — not started. 7 Testing — PARTIAL (host suite; QEMU suites unrun in 1.2). 8 Hardware — not started, blocked on device choice. 9 Stability — not started. 10 Release — not started. WrathAI — 0.1.0 prototype with real local inference, CI-verified on x86-64 (`docs/wrathai/WRATHAI_ROADMAP.md`).

## 1.3 / 1.4 / 1.5
See `docs/FEATURE_PLAN.md` (classification of every proposed feature, roadmap, owner decisions) and `docs/MULTIARCH.md`.

## Next (in order)
0. **Obsidian platform track** (see `WRATHOS_BUILD_READINESS.md` section 10 and `docs/platform/`): re-run the platform probe, test whether a prebuilt emulator image boots on the KVM-enabled runner, owner picks a non-primary test device, then (with explicit owner approval) a GSI try-out, then a rented AOSP build host. No Android image exists yet.
1. **Verification gap: closed for the QEMU lab** (CI runs `build.sh`, boot, net, bare tests; sources pinned; reproducibility shown across two runners). Remaining: replace the committed `Image`/`initramfs.cpio.gz` with CI-built ones (artifact download is not possible from the authoring sandbox; needs an explicit decision on how to publish them), verify upstream PGP signatures, a release process (versioning, checksums, signing). Then add in-guest selftest checks for the 1.2 hardening (`core_pattern`, per-interface redirects, `admin=0` unprivileged) — deliberately not added yet because they would fail against the old shipped `init`/`Image`.
2. **Owner decision:** confirm or reject AOSP-first. If confirmed: rent/provision an x86-64 Linux builder (≥64 GB RAM, ≥400 GB disk), fetch the AOSP manifest for the chosen Android release, pin the tag in ARCHITECTURE.md, do a stock `aosp_cf_arm64`/Cuttlefish build and boot it (first AOSP evidence).
3. Choose a first physical device using the criteria in DEVICE_COMPATIBILITY.md; research bootloader, kernel/vendor sources, recovery; owner performs any flashing manually.
4. Add WrathOS identity as an AOSP product (branding, no telemetry audit of default packages, F-Droid-style app source decision), then launcher/Settings.
5. Signed OTA design + recovery test in Cuttlefish before any phone.
6. QEMU lab (continues in parallel, optional): netfilter/TUN/cgroups/Landlock/dm-crypt kernel options, encrypted persistent storage test, per-app UID experiments that feed the AOSP privacy design.
