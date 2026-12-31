# Wrath package manager `wpm` (design only: nothing here is implemented)

## Position
No downloader is shipped until packages can be verified. Unverified code from the network would give a network attacker the system.

## Reuse or build
| Option | Fit | Verdict |
|---|---|---|
| `apk` (Alpine) | small, signed indexes; repositories are built against musl | preferred to evaluate first; adds a dependency and a trust root that is not ours |
| `opkg` | small, embedded; signature checking depends on how it is built | evaluate second |
| own `wpm` | full control, full burden (format, signing, dependency solving, updates) | only for a minimal verified installer, never a new solver |

## Minimum safe design
- Package = archive plus manifest (name, version, architecture, SHA-256 of every file, declared dependencies).
- One **signed index** (Ed25519) listing package hashes; public key shipped in the image; signature and hash checked **before** anything is unpacked.
- Reject absolute paths, `..`, links leaving the install root, setuid bits, device nodes. No install scripts.
- Versions only move forward unless the user explicitly asks; expired indexes are refused (replay protection).
- Install into a new directory and switch a symlink, so removal and rollback are a switch back.
- Offline first: install from a local file; fetching is a separate, explicit step.

## Prerequisites
Persistent storage (today an install would vanish at reboot), a signing key kept **off** this repository and off CI, and someone responsible for it. The key custody is an owner decision.

## First useful step
A verifier only: `wpm verify <package> <index>` with tests for tampered, truncated, downgraded and path-escaping packages.
