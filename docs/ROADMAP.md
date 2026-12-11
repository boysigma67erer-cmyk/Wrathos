# Roadmap (status is honest; see STATUS.md for per-component classes)

Phases: 1 Audit — DONE (1.1, extended 1.2). 2 Architecture — AOSP-first RECOMMENDED, awaiting owner confirmation (ARCHITECTURE.md). 3 Core system — PARTIAL (QEMU boot lab, init, rootfs). 4 Mobile UI — not started. 5 Privacy/Security — PARTIAL (hardening + host tests; no permissions/encryption). 6 Apps/compat — not started. 7 Testing — PARTIAL (host suite; QEMU suites unrun in 1.2). 8 Hardware — not started, blocked on device choice. 9 Stability — not started. 10 Release — not started. WrathAI — paused.

## Next (in order)
1. **Close the 1.2 verification gap** (needs a Linux host with QEMU and an AArch64 toolchain; GitHub Actions can do this from a phone — push the repo, download the artifacts): run `build.sh`, then `tools/wrath test all`, `test net`, `test bare`. Commit the rebuilt `Image`, `initramfs.cpio.gz`, `wrath-core.elf` and `Image.built-from`. Fix whatever fails; update TESTING.md. Then add in-guest selftest checks for the 1.2 hardening (`core_pattern`, per-interface redirects, `admin=0` unprivileged) — deliberately not added yet because they would fail against the old shipped `init`/`Image`.
2. **Owner decision:** confirm or reject AOSP-first. If confirmed: rent/provision an x86-64 Linux builder (≥64 GB RAM, ≥400 GB disk), fetch the AOSP manifest for the chosen Android release, pin the tag in ARCHITECTURE.md, do a stock `aosp_cf_arm64`/Cuttlefish build and boot it (first AOSP evidence).
3. Choose a first physical device using the criteria in DEVICE_COMPATIBILITY.md; research bootloader, kernel/vendor sources, recovery; owner performs any flashing manually.
4. Add WrathOS identity as an AOSP product (branding, no telemetry audit of default packages, F-Droid-style app source decision), then launcher/Settings.
5. Signed OTA design + recovery test in Cuttlefish before any phone.
6. QEMU lab (continues in parallel, optional): netfilter/TUN/cgroups/Landlock/dm-crypt kernel options, encrypted persistent storage test, per-app UID experiments that feed the AOSP privacy design.
