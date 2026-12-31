# Security

No independent audit or certification exists. Nothing here is a claim that the system is secure; it lists what is implemented, how it was checked, and what is missing.

## Reporting a vulnerability
Use GitHub **private vulnerability reporting**: the repository's Security tab, "Report a vulnerability". Please do not open a public issue for a security problem. This is an experimental project: there is no response-time promise.

## Protected assets
Data in guest RAM; network identity (MAC/hostname/DNS); integrity of the boot chain (not yet protected).
## Attackers considered
A: malicious process inside the guest. B: network attacker when `--net`. C: someone controlling boot parameters. D: the host (Android/Termux/PC) running QEMU.

## Implemented
Verification level: **S** = in-guest selftest (reproduced in CI, 22/22), **H** = host-tested against the real source, **C** = config checked statically, **U** = in the source and in CI-built binaries, but NOT in the old binaries committed to the repository.
- Unprivileged session (uid 1000) with no_new_privs; fail-closed privilege drop (S, H). `admin` parsing is now fail-closed: only bare `admin` or `admin=1|on|yes|true` give root; `admin=0|off|no|false|<junk>` stay unprivileged (H, U).
- Session processes get default signal dispositions and an unblocked mask (SIGINT no longer inherited as ignored) (H, U).
- Network hardening applied to every interface and `all`/`default`: no ICMP/IPv6 redirects, no source routing, rp_filter, no RA (H, U). `core_pattern` → `|/bin/false` (H, U). Networking refuses to start without entropy for the MAC (H, U).
- No setuid files in the initramfs, uid/gid 0 ownership, no world-writable paths: enforced by `tools/initramfs.py check` (executed on the shipped archive).
- Kernel pointers/dmesg/ptrace restricted; noexec+nosuid tmpfs for /tmp, /run, /dev/shm; hidepid on /proc; no /dev/mem; user cannot mount or signal init (S).
- Kernel options: STACKPROTECTOR_STRONG, SYN_COOKIES, RANDOMIZE_KSTACK_OFFSET added to `kernel.config` (C, U — the shipped `Image` does NOT have them). `build.sh` fails if a REQUIRE option is missing from the *resolved* config.
- wrathinit build flags in `build.sh`: stack protector strong, `_FORTIFY_SOURCE=2`, full RELRO, static (never run).

- 1.3-dev (host-tested; booted and checked in CI run `51605652727`; runtime effect of each kernel option not asserted separately): `secaudit` live audit; heap freelist randomisation and hardening (`SLUB_TINY` was disabling them), `VMAP_STACK`, KPTI, SW PAN, E0PD, no `LEGACY_TIOCSTI`; `run.sh` no longer lets `$TERM` add kernel arguments. Details: `docs/AUDIT_1.3.md`.

## NOT implemented (honest list)
Verified boot, signed/rollback-safe updates, encrypted storage, mandatory access control (SELinux), per-app UIDs and enforced app sandboxing (`wsandbox` is an experimental, opt-in tool: `docs/design/SANDBOX.md`), permission broker, secure IPC, audit log, recovery mode, dependency/CVE auditing, source-hash pinning of BusyBox/Linux downloads (optional env vars only).

## Known boundaries / limits
- C: the `admin` argument gives a root shell; without verified boot anyone who controls the command line controls the guest.
- D: the host can read all guest memory. WrathOS in QEMU cannot protect against its host.
- All sandboxing is DAC-only; a kernel bug defeats it.
- For a phone, security properties come from the platform chosen (ARCHITECTURE.md): Android-based verified boot, SELinux, A/B updates exist upstream but are **not part of this repository's build**.
