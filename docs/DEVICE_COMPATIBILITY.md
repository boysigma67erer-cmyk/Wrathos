# Device compatibility database

Rules: hardware support is evaluated per device; universal compatibility is never claimed; **no unlock, root, flash or erase action is performed or scripted by this project**; nothing here is hardware-tested unless the row says so. `tools/wrath device-check` is read-only.

## Records

### QEMU `virt` (arm64, cortex-a72) — virtual machine
| Field | Value |
|---|---|
| SoC | none (emulated) |
| Kernel version | Linux 6.6 (`kernel.config`) |
| Boot requirements | `qemu-system-aarch64 -M virt`, `Image` + `initramfs.cpio.gz` (`run.sh`) |
| Driver status | virtio only (console/net/blk-less); no display, touch, audio, GPU, modem |
| Working features | Serial console shell, optional user-mode networking (`--net`) |
| Known problems | Verified in CI (QEMU software emulation on an x86-64 runner): boot, 22/22 selftest, DHCP networking. Not run on Termux/ARM hardware. Committed `Image`/`init` predate 1.2 fixes (CI-built ones have them). |
| Install requirements | none (not an install) |
| Recovery procedure | Close QEMU (Ctrl+A, X). Nothing persists. |
| Hardware tested | No (virtual) |

### realme Note 60x (Android 16) — owner's current phone
| Field | Value |
|---|---|
| SoC | Unisoc T612 (from published spec sheets; confirm with `tools/wrath device-check`) |
| Kernel version | unknown (read with `device-check`) |
| Boot requirements | unknown. Bootloader lock state **unverified**. Unlocking is vendor-controlled and wipes data. |
| Driver status | none exist for WrathOS (GPU, display, touch, modem, Wi-Fi, camera all need vendor code) |
| Working features | none |
| Known problems | Unknown whether kernel/vendor sources are available for Android 16; unknown whether verified boot allows user keys |
| Install requirements | not defined. **UNSUPPORTED — do not use as a test target.** |
| Recovery procedure | none defined. Do not modify the device until one is tested. |
| Hardware tested | No |

## Selecting a first physical target (criteria; derived from the GrapheneOS FAQ requirements and the AOSP-first recommendation in ARCHITECTURE.md)
A candidate must have **all** of: unlockable bootloader by an official supported method; kernel and vendor/device trees available for the Android branch chosen; monthly security patches for firmware and drivers; verified boot with rollback protection that works after re-locking with the project's own key; A/B slots with automatic rollback; a documented, *tested* recovery path (e.g. restoring factory images); ≥5 years of updates. GrapheneOS states that for most devices the hardware/firmware prevent a reasonably secure result and supports only Pixel phones — expect the same constraint here. Before committing to any model re-verify that its Android 16 (or newer) device trees are actually published (the Android 16 release thread reported missing Pixel manifests at release; later status not verified by me).
Procedure before any physical test: exact model, full backup, written recovery steps, explicit owner approval, then manual steps by the owner. Never automated.

## Template for new devices
Device model · SoC · Kernel version · Boot requirements · Driver status (per: display, touch, GPU, camera, audio, Wi-Fi, Bluetooth, cellular, GPS, NFC, fingerprint, sensors, battery, USB, storage) · Working features · Known problems · Installation requirements · Recovery procedure · Tested by/when/how.
