# Project decisions (made 2026-12-31 by the lead developer, delegated by the owner)

Each decision is reversible and says what would change it. None of them claims anything is built or tested.

| # | Question | Decision | Why / what would change it |
|---|---|---|---|
| 1 | Copyright holder wording | Keep **"The WrathOS authors"** (the common collective form) in `NOTICE.md`. No personal or legal name is written into the project. | Avoids putting a legal identity into the repo on the owner's behalf. The owner may replace it with a name or company at any time; a lawyer should confirm before a public release. |
| 2 | AOSP-first? | **Yes, as the working direction**, still marked *unvalidated* (`docs/platform/FEASIBILITY.md`). | The only route to Android app compatibility. It becomes "validated" only when a Cuttlefish (emulator) build boots; nothing is advertised before that. |
| 3 | Test device | **No physical device.** The only test targets are QEMU (AArch64 lab) and, later, Cuttlefish. | A phone needs an unlocked bootloader and risks the owner's data. A spare device may be named later; `devices/` gate stays: no "supported" without boot and hardware evidence. |
| 4 | Build-machine budget | **Free GitHub-hosted runners only; no paid hardware.** | A full AOSP build does not fit free runners (disk, time), so it is deferred, not faked. A rented build host is a future owner decision if Cuttlefish is wanted. |
| 5 | Private vulnerability reporting | **Wanted, but not enabled**: the sandbox is not allowed to change repository settings (HTTP 403). | The owner must switch it on: repository Settings, Security, "Private vulnerability reporting". `docs/SECURITY.md` should then point to it. |
| 6 | CI publishing binaries | **Not done.** Needs the owner to name that action explicitly (an earlier attempt was blocked as unsafe). | Committed `Image`/`init` stay stale; CI artifacts are the current builds. |
| 7 | Merging PR #1 | **Not merged.** Merging needs the owner's explicit approval. | CI is green (runs 51605652727, 51607500835, 51607507020). |
