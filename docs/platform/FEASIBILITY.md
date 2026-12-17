# WrathOS Obsidian: multi-device Android platform, feasibility study

Status: **study only.** No AOSP source has been fetched, no Android image has been built or booted, and no
physical device has been touched. Every statement below is marked *verified* (read from the cited page during
this project), *CI-measured*, or *unverified* (from memory; must be checked before it is relied on).

## 1. Question

Can WrathOS become an Android-compatible operating system that supports many devices from many
manufacturers, instead of one phone? And which parts of the current WrathOS Core (the QEMU Linux lab in this
repository) carry over?

## 2. Short answer

- A **multi-device AOSP-based platform is feasible in principle**, because Android's architecture separates the
  device-specific vendor layer from the generic system layer (Treble). It is a large, long-term integration and
  maintenance effort, not a one-off build.
- **"Support as many devices as possible" cannot mean one build for all.** Support is per device, because
  kernels, vendor HALs, firmware, bootloaders and partition layouts differ (see section 4).
- **This repository cannot build any Android image today.** It contains no AOSP manifest, no device tree, no
  vendor configuration. The only thing it builds is the QEMU Linux lab (Linux 6.6 + BusyBox + `wrathinit`).
- The AOSP-first direction is a **recommendation, not a validated result.** The cheapest validation steps are
  in section 7; none have been done yet.

## 3. Approaches evaluated

| Approach | What it is | What was verified | Fit for WrathOS |
|---|---|---|---|
| **A. Generic System Image (GSI)** | One system image that runs on any Treble device that launched with Android 9 or later | *Verified* ([GSI page](https://source.android.com/docs/core/tests/vts/gsi), [Android 16 GSI release notes](https://developer.android.com/about/versions/16/gsi-release-notes)): needs a bootloader-unlocked Treble device; targets arm64 and x86_64, with or without GMS; Google validated the Android 16 GSI only on a listed set of Pixel phones; GSIs are not CTS-approved; known issues are listed (a reboot-failure workaround; a GMS image may not fit the system partition) | Best **first** experiment: lets many devices be *tried* without per-device work. Not a product on its own, because vendor-side bugs and missing features appear per device, and untested devices cannot be advertised |
| **B. Device-specific AOSP builds** | Per-device product config, kernel and vendor blobs (the LineageOS model) | *Verified* ([LineageOS wiki](https://wiki.lineageos.org/)): blobs are listed in `proprietary-files.txt` and pulled from a device or stock dump by extract scripts (Python since LineageOS 22) | The realistic route to **real** support of a device. Cost grows linearly with devices and Android releases |
| **C. Cuttlefish / emulator images** | Virtual Android device for CI | *Unverified here:* that Cuttlefish runs on the free GitHub runners (needs KVM). The platform-probe workflow measures `/dev/kvm` | Needed for automated compatibility testing (section 6). An emulator is never a hardware-support claim |
| **D. Halium / UBports** | Linux userland on Android vendor drivers | *Verified* ([UBports docs](https://docs.ubports.com/)): depends on Halium HAL and vendor blobs, tied to specific Android versions (7.1 to 13 listed); ports are unpredictable | Alternative if Android app compatibility were dropped. Does not preserve it |
| **E. Mainline Linux phones** | postmarketOS-style | *Unverified here:* per-device driver completeness | Does not preserve Android app compatibility; very few devices have complete modem and camera support (from memory) |

## 4. Why one build cannot cover every device (what must be investigated per device)

| Layer | Why it differs per device | Where the answer comes from |
|---|---|---|
| Bootloader | Many vendors lock it; some cannot be unlocked at all; unlock erases data | Vendor documentation and the owner's own test; never done automatically |
| Verified boot (AVB) | Whether a custom key can be enrolled decides whether verified boot can stay fully enabled with a WrathOS build | Per device; registry field `avb_custom_key` |
| Kernel | Vendor kernels are device-specific; GKI devices (Android 12+ 5.10 and later) separate the generic kernel from vendor modules | Per device; registry field `gki`, `kernel_source_published` |
| Partitions | A/B slots, dynamic partitions | Per device; registry fields `ab_slots`, `dynamic_partitions` |
| Vendor HALs and firmware | Camera, modem, GPU, sensors; proprietary and often redistributable only under restrictions | Per device; legal review needed before any redistribution (not decided here) |
| Treble | Required for GSI; devices launched before Android 8 may lack it | Registry field `treble` |

Not every Android device can run the same build; the registry records which facts are known and which are
not (`null`).

## 5. Resources

| Item | Needed | Measured / verified |
|---|---|---|
| AOSP full build host | x86-64, at least 400 GB disk, at least 64 GB RAM | *Verified* ([AOSP requirements](https://source.android.com/docs/setup/requirements)) |
| GitHub free runner (x86-64) | | *CI-measured:* 4 vCPU, about 15.7 GB RAM, 88 to 106 GB free disk. **Too small for a full AOSP build** |
| GitHub free ARM64 runner | | *CI-measured:* 4 cores, about 15.9 GB RAM |
| AOSP source cadence | | *Verified earlier* ([Android Authority](https://www.androidauthority.com/aosp-source-code-schedule-3630018/)): source now published twice a year, which affects rebase planning |

So full AOSP builds need a rented or self-hosted build machine. The free CI can still run light work: registry
checks, manifest checks, linting, unit tests, and (if KVM is present) testing prebuilt images.

## 6. Legal and branding constraints (verified from the [compatibility overview](https://source.android.com/docs/compatibility/overview))

- "Android-compatible" means meeting the Compatibility Definition Document and passing the Compatibility Test
  Suite. An AOSP build is **not automatically compatible.** The Android trademark is for compatible devices.
- Google Mobile Services is licensed separately. WrathOS Obsidian will not ship it. Whether to support microG
  is a later decision.
- Until a WrathOS build passes CTS on a device, call it "AOSP-based" and never "Android-compatible certified".
- *Unverified and to be checked before launch:* how Google's developer-verification requirement applies to apps
  on non-certified builds; redistribution rights for each vendor blob; the licence of every proprietary file.

## 7. Cheapest validation steps, in order (none done yet)

1. **Probe (workflow written, not yet read):** runner resources, `/dev/kvm`, reachability of the AOSP manifest
   and an `android-16.0.0_r*` tag, and a `repo init` without sync. It decides whether CI can do more than lint.
2. **Pick one non-primary test device** (owner decision) and record its facts in `devices/` from public sources.
3. **GSI try-out by the owner** on that device, with a recovery path, after the owner gives explicit written
   approval. WrathOS tooling never unlocks, flashes or wipes anything by itself.
4. **Only then** decide on a rented build machine and begin a device-specific build.

## 8. Decisions needed from the owner

- Confirm or reject the AOSP-first, multi-device direction (this document recommends it, unvalidated).
- Name the first test device (not the owner's primary phone).
- Decide on a build machine budget, or a self-hosted runner.
- Confirm the copyright holder wording in `NOTICE.md` (still the placeholder "The WrathOS authors").
