# Architecture

## What exists today (VM-only, Linux-first prototype)
QEMU `virt` (arm64) → Linux 6.6 minimal hardened kernel (`kernel.config`) → `wrathinit` (PID 1, C) → static BusyBox in an initramfs (RAM-only). `bare/` is an independent from-scratch AArch64 kernel (UART shell, RAM fs): a learning/diagnostic core, not part of the Linux path.
This is a testable *base-system prototype*. It is not a phone OS: no display stack, no app framework, no hardware support. See STATUS.md.

## Architecture decision (directive §2): RECOMMENDATION CHANGED IN 1.2

**Recommendation: AOSP-first** (Android Open Source Project as the foundation, Linux kernel underneath, WrathOS framework/system apps/services on top, Linux apps via a contained compatibility layer). This reverses the 1.1 position ("Linux-first, Android as an isolated subsystem"). It is a *recommendation awaiting the project owner's confirmation*: no AOSP tree has been fetched or built, so nothing below was validated by running it.

### Why (and what each claim rests on)
| Criterion | Linux-first | AOSP-first |
|---|---|---|
| Real-phone hardware support | Every device needs a GNU/Linux-style graphics, modem, camera, audio and sensor stack. Phones ship vendor drivers/HALs written against Android's userspace. Without mainline drivers you end up running the Android vendor stack underneath anyway (libhybris/Halium-style), i.e. AOSP-first with extra layers. *(background knowledge, not verified this session)* | Vendor HALs, firmware and kernel are delivered in the form Android expects. This is the route every shipping custom ROM uses. |
| Android app compatibility | A second OS (container/VM) running Android; partial, costs RAM/battery, no Play Services. | Native. Still no Google Play Services (directive: never claim them). |
| Linux app compatibility | Native. | Needs a container/VM layer (Terminal-style); partial. |
| Privacy/security building blocks | Must build sandboxing, permissions, verified boot, update stack from scratch. | Android supplies app sandboxing (per-app uid + SELinux), permission system, verified boot, A/B updates; GrapheneOS shows what hardening on top looks like. |
| Developer workload | Very large: compositor, shell, app runtime, telephony, power management, everything. | Large but the base exists; effort goes into system apps, policy and privacy features. |
| Build/dev infrastructure | Light; QEMU-testable today (what this repo does). | Heavy: source.android.com lists **64-bit x86 host, ≥400 GB free disk (250 checkout + 150 build), ≥64 GB RAM** for the build. Impossible on a phone/Termux → remote builder required. |
| Long-term updates | You maintain everything. | Security patches published monthly in a security-only branch; **but Google now publishes AOSP source only twice a year (Q2, Q4) from 2026** (Android Authority, 2026-01-06), so downstream work depends on infrequent drops. |

Evidence consulted this session (fetched, not recalled): source.android.com *Requirements* (build host size); Android-building group post of 2025-06-10 announcing Android 16 AOSP (tag `android-16.0.0_r1`, build BP2A.250605.031.A2; replies in that thread report missing Pixel device manifests/tags and a Cuttlefish build failure at release, status afterwards not verified by me); Android Authority 2026-01-06 on the twice-yearly source cadence; the GrapheneOS FAQ (supports only Pixel phones; lists its requirements: monthly firmware+OS patches within a week, verified boot with rollback protection and a displayed key fingerprint, A/B updates with rollback, hardware memory tagging, isolated radios, StrongBox keystore, ≥5 years of updates; "for most devices, the hardware and firmware will prevent providing a reasonably secure device").

### What this means for the project
1. The **real-phone path is AOSP-based**, on a device chosen against the criteria in DEVICE_COMPATIBILITY.md (unlockable bootloader, available kernel + vendor trees, monthly firmware, verified-boot with user keys, A/B). Most phones, including the owner's current one, fail those tests today.
2. **Pin the Android release branch/tag only after fetching it** from the AOSP manifest. Candidate: `android-16.0.0_r1` (see above). A newer release (e.g. Android 17) may exist; the 2026 cadence change means check `android-latest-release`. Not decided, not built.
3. Required infrastructure before any AOSP work: a remote x86-64 Linux builder meeting the numbers above (rented VM or CI), and a way to run Cuttlefish (needs a Linux host with KVM) for emulator-level tests; CTS/VTS are only meaningful on such a build.
4. This repository stays valuable as the **testable base-system lab**: the hardening checks, initramfs/PID-1 testing practice and the honest test matrix carry over; the QEMU prototype itself will not become the phone OS.
5. Do not combine two full OSes unnecessarily (directive): under AOSP-first, `wrathinit` is **not** a second init; it would be retired for the phone image (Android `init` is the init).

### Open questions (cannot be answered from this environment)
- Which exact first phone? (needs owner's decision; exact model, backup, tested recovery, explicit approval before any flashing; nothing is ever flashed automatically.)
- Is the owner's budget/time for a remote builder available? If not, AOSP-first is blocked (class 5), and the only continuable work is the QEMU lab.
- Android 16 vs a newer branch.

## Planned layers (AOSP-first; none exist)
kernel + vendor/HAL → Android init/framework (AOSP) → WrathOS system apps/launcher/settings → privacy/permission layer → Linux-app container → signed OTA + recovery.

## Android platform direction
The multi-device AOSP-based proposal (layers, device-porting framework, OTA, testing, and which parts of this lab carry over) is in `docs/platform/ARCHITECTURE.md`. It is a proposal; this document describes only the QEMU lab.
