# WrathOS Obsidian platform architecture (proposal)

Status: **proposal.** Nothing in this document is implemented except the device registry (`devices/`,
`tools/devices.py`) and the CI discipline it reuses. See [FEASIBILITY.md](FEASIBILITY.md) for what is verified.

## 1. Layers

```
+--------------------------------------------------------------+
| WrathOS apps and UI (original): launcher, Settings, SystemUI,|
| Advanced Mode tools, privacy dashboard, optional WrathAI      |   shared, one codebase
+--------------------------------------------------------------+
| WrathOS platform layer: product makefiles, overlays,          |
| hardening and privacy defaults, SELinux policy additions      |   shared, one codebase
+--------------------------------------------------------------+
| AOSP (pinned release tag, unmodified where possible)          |   upstream
+--------------------------------------------------------------+
| Device layer: device config, kernel config/source pointer,    |
| vendor blob list, fstab/partition notes, signing profile      |   one directory per device
+--------------------------------------------------------------+
| Vendor partition (HALs, firmware): from the device vendor     |   never modified by WrathOS
+--------------------------------------------------------------+
```

The platform layer must build against the AOSP framework only, so the same system image can in principle run on
any Treble device (Path A). Device directories hold only what cannot be generic.

## 2. Repository layout (planned; none of it exists yet except `devices/`)

| Path | Contents |
|---|---|
| `devices/<id>.json` | Registry record: facts, sources, test evidence, status (exists; schema enforced by `tools/devices.py`) |
| `platform/manifest/` | `repo` manifest pinning AOSP to a release tag and WrathOS projects to commits |
| `platform/product/` | Shared product makefiles (`wrathos_common.mk`), overlays, SELinux additions |
| `platform/apps/` | Original system apps (launcher, Settings, setup wizard) |
| `platform/devices/<id>/` | Per-device build config, referenced by the registry record |
| `platform/tools/` | Build driver, blob-list checker, release signing wrapper (no keys in the repo) |

A device is added in three steps: a registry record (`candidate`), a device directory, then evidence. The
registry refuses a higher status without evidence (tests exist: `tests/host/test_devices.py`).

## 3. Device-porting framework (planned)

1. **Collect facts** into the registry record: SoC, launch Android version, Treble, GKI, A/B and dynamic
   partitions, bootloader unlockability, AVB custom-key support, kernel source availability. `null` means
   unknown; unknown facts block the later steps.
2. **GSI try-out** (status `gsi-booted`): owner boots a prebuilt GSI, attaches a dated report with the exact
   image hash.
3. **Device build** (status `build-booted`): device directory, blob extraction recipe (list only; blobs are not
   committed until a legal review), reproducible build, boot report.
4. **Hardware test** (status `hardware-tested`): all items in the registry's hardware list pass or are marked
   not-applicable only where allowed (cellular, GPS).
5. **OTA and recovery tests** (status `supported`): an update is applied and rolled back on the device; a
   maintainer is named.

Support classes follow the directive: Officially supported, Community supported, Experimental, Unsupported. In
the registry the class is derived from the status; nothing can be hand-labelled "supported".

## 4. Updates (OTA), planned

- **A/B (Virtual A/B on newer devices):** the update is written to the inactive slot; failed boot returns to the
  old slot. *Verified* from the [A/B documentation](https://source.android.com/docs/core/ota/ab). That page does
  not describe payload signing or rollback protection; those are WrathOS design tasks.
- **Signing:** release keys stay offline and never enter this repository or CI. Per-device update channels so a
  build for one device is never offered to another. Rollback-index handling needs a per-device AVB review.
- **Devices without A/B:** recovery-based updates only, and tested separately.
- Nothing updates a device automatically. The first updater will only download and verify; installing needs the
  user's confirmation.

## 5. Automated testing (planned, ordered by cost)

| Level | What | Where | Claim it supports |
|---|---|---|---|
| Registry | Schema, evidence gate, matrix in sync | CI `host` job (exists) | Docs match evidence |
| Manifest/lint | Manifest resolves, blob lists well-formed, no secrets | CI | Repo hygiene |
| Emulator | Boot a prebuilt image on Cuttlefish and run VTS/CTS subsets | CI if `/dev/kvm` exists (probe decides), else a rented machine | The platform layer boots on a reference virtual device. **Not** a hardware claim |
| Device lab | Boot, essential hardware checklist, OTA/rollback on a real device | Owner or community tester, report in the registry | The only evidence that can raise a device's status |
| Compatibility | Full CTS run | Rented machine/device | The only basis for the word "compatible" |

## 6. What WrathOS Core can and cannot supply

| Part of the current repository | Reusable? | Why |
|---|---|---|
| CI discipline: pinned sources with fail-closed hashes, determinism, honest SKIPPED reporting, evidence-read-from-logs rule | **Yes** | Process, not code |
| Reproducible-build checks (`reproducible`, `cross-job-reproducibility`) | **Yes, pattern** | Same method applies to image hashes |
| Hardening checklist and in-guest selftest ideas (`kconfig-check.sh`, `selftest`) | **Partly** | Kernel options and sysctl ideas transfer; Android uses its own kernel config fragments and SELinux |
| Device registry and evidence gate (`devices/`, `tools/devices.py`) | **Yes** | Built for this |
| Release workflow and versioning rules (`docs/RELEASING.md`) | **Yes** | Process |
| WrathAI (`wrathai/`) | **Maybe, later** | Needs an Android packaging decision (Termux-style native or app). Not validated on Android |
| `wrathinit` | **No** | Android uses its own `init` and `ueventd` |
| BusyBox initramfs and `build.sh` | **No** | Android builds with its own build system (Soong/Make) |
| `bare/` kernel, `run.sh`, QEMU tests | **No** (lab only) | Not part of an Android image |

## 7. Privacy and security rules carried into the platform (from the directive)

No telemetry by default; no network call without a documented purpose; privileged components listed and
documented; no backdoors; no weakening of AVB, SELinux or sandboxing to make a build easier. Standard,
Advanced (no root) and Root Advanced are separate modes and each feature is labelled honestly. None of this is
implemented in an Android build yet.

## 8. Open risks

- Maintenance cost per device and per Android release (source published twice a year) is the main long-term risk.
- Some devices cannot be unlocked or cannot keep verified boot with a custom key; they stay Unsupported.
- Vendor blob redistribution rights are unreviewed.
- A free-runner CI cannot build AOSP; budget for a build machine is unresolved.
