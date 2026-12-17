# WrathOS device support strategy

Rule that overrides everything else here: **a device is never advertised as supported without recorded boot and
hardware testing.** `tools/devices.py` enforces it: it refuses a status without dated, attributed evidence, and
the public matrix in [../DEVICE_COMPATIBILITY.md](../DEVICE_COMPATIBILITY.md) is generated from the registry,
never edited by hand.

## 1. Status ladder

| Status | Meaning | Evidence the registry requires |
|---|---|---|
| `candidate` | Named, nothing known | none |
| `researched` | Facts collected from public sources | at least one source URL |
| `gsi-booted` | A generic system image booted on it | GSI boot report (date, tester, image hash) |
| `build-booted` | A WrathOS device build booted | build boot report |
| `hardware-tested` | Essential hardware checked | build boot + hardware report with every component pass (cellular and GPS may be n/a) |
| `supported` | Fit to recommend | all of the above + OTA report + recovery report + named maintainer |

The latest report of each kind must be a pass. Evidence is an https URL or a SHA-256. Dates are checked.

## 2. Support classes (directive) and how they map

| Class | Mapping |
|---|---|
| Officially supported | `supported` and maintained by the project |
| Community supported | `supported` with a community maintainer |
| Experimental | `gsi-booted`, `build-booted`, `hardware-tested` |
| Unsupported | `candidate`, `researched`, or a device that cannot meet the gates (e.g. locked bootloader) |

## 3. Choosing devices (criteria, not a list)

A device is a good early candidate when public sources show: unlockable bootloader by an official method;
Treble (launched with Android 9 or later); A/B partitions; published kernel source; a custom AVB key can be
enrolled; an active community or the vendor supplies factory images. The only device the project has any
published verified fact about is the Pixel 8a (Google's Android 16 GSI notes list it as validated). That makes it
a *candidate reference device*, not a supported one. The realme Note 60x named earlier by the owner has no
researched facts at all and stays `candidate`.

## 4. Roadmap by phase (each phase ends in evidence, not a claim)

1. **Registry and gates** (done, CI-checked): schema, evidence rules, generated matrix.
2. **Probe** (workflow written, not yet read): CI resources, KVM, AOSP manifest reachability.
3. **First reference device**: owner picks a non-primary device; facts recorded; GSI try-out with explicit owner
   approval.
4. **Emulator CI**: boot a prebuilt image on Cuttlefish if KVM is available.
5. **First device build** on a rented machine; reproducibility check across two builds.
6. **Second device family** to prove that platform code and device code are really separate. If adding it needs
   changes to shared code, fix the layering before adding a third.
7. **OTA**: signed per-device channel, A/B apply and rollback tested on a real device.

## 5. Community contribution

Testers submit a report: device model/variant, image hash, install method, which hardware items passed, logs.
Reports go in as registry evidence via pull request. A maintainer reviews and `tools/devices.py check` must pass.
Reports from unknown testers can raise a device to at most `gsi-booted` or `build-booted`, never `supported`.

## 6. What the project will not do

- Unlock a bootloader, flash, wipe or factory-reset any device automatically, or on the owner's primary phone.
- List a device as supported on the basis of an emulator, a build that compiled, or the vendor's spec sheet.
- Commit signing keys, vendor blobs without a legal review, or credentials.
- Promise "all devices". Unsupported devices are listed as Unsupported with the reason.
