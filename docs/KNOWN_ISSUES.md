# Known issues (WrathOS 1.2 + 1.3-dev, updated 2026-12-24)

**1.3-dev:** the open findings are in `docs/AUDIT_1.3.md` (OPN-01..10). The kernel changes of 1.3-dev and the new in-guest tools have not yet been run in a booted guest; read CI before relying on them. The list below is the 1.2 list, still valid unless the audit ledger says otherwise.

## The committed binaries are older than the source (action: take the CI-built ones)
1. **`init` inside the committed `initramfs.cpio.gz` is the pre-1.2 `wrathinit`.** It still has the bugs fixed in source: `admin=0` grants root; Ctrl-C ignored; lost shutdown signal/zombies at the power menu; empty `nameserver` for `dns=`; DHCP failure reported as "ON". Only `etc/udhcpc.script` (mode) was fixed in that archive. CI rebuilds a correct archive on every run (workflow artifact `wrathos-build`).
2. **The committed `Image` is the 1.1 kernel**: no stack protector, SYN cookies or kernel-stack offset randomization; default hostname string "scratchos". CI-built kernels have the options (resolved config passes the REQUIRE checks). `Image.built-from` records the config hash of the committed Image; `tests/kconfig-check.sh` prints a NOTE while it differs.
3. **The committed `bare/wrath-core.elf` was built with clang in the authoring sandbox** (valid 3-segment layout, `tools/elfcheck.py` OK); CI boots it before rebuilding (14/14), and CI also builds and boots its own gcc build. Use `make -C bare clean all` to rebuild: plain `make` can consider a freshly checked-out ELF up to date (this bit CI run 1).
4. CI artifacts are the only place the rebuilt binaries exist; they are not committed back. A first attempt to automate publishing them to a branch was blocked by an automatic safety check and has not been retried.

## Verified only on the host, not in a booted guest
5. 1.2 fixes `admin=0` fail-closed parsing, Ctrl-C/signal handling, the shutdown-signal race, `dns=` validation, no-entropy → offline, per-interface redirect hardening. The in-guest selftest does not cover them yet.
6. `core_pattern` hardening does nothing on the current kernel config (CONFIG_COREDUMP is off); harmless defense-in-depth.

## Unverified (never executed)
7. `run.bat` (Windows).
8. Everything on Termux/ARM hardware and on any physical phone. No boot-time or performance numbers exist.
9. The sandbox that wrote 1.2 could not download CI artifacts, so their contents have not been inspected beyond what the CI logs print.

## Build / supply chain
10. Source tarballs are now official release tarballs pinned in `sources.sha256` (hashes agreed by 3 independent hosts plus the upstream checksum file) and verified fail-closed. **Not done:** verifying the upstream PGP signatures. In CI run 48962975203 `busybox.net` failed at least once and the second mirror served the (hash-matching) file, so fetching depends on mirrors being up. Reproducibility: `Image` was identical in all three builds of run 49042664719 (two runners/jobs). `initramfs.cpio.gz` was **not** identical across jobs (cpio recorded filesystem inode/device numbers); fixed by `tools/initramfs.py normalize`; run `49063745206` shows both identical across the `build` and `reproducible` jobs. Not verified across different build paths, toolchain versions or distributions.
11. The bare kernel now has separate R-X / R-- / RW- segments (checked by `tools/elfcheck.py`), but it runs with the MMU off, so nothing is actually enforced: no memory protection at all.
12. License: `LICENSE` (GPL-2.0-or-later for original code) and `NOTICE.md` exist. **The copyright-holder wording is a placeholder the owner must confirm.** Shipping binaries next to copies of the corresponding upstream source is planned, not done.

## Design limitations (unchanged)
13. `admin` boot arg = root shell (fail-closed parsing: only bare `admin` or `admin=1|on|yes|true`); no verified boot, so whoever controls the command line controls the guest.
14. No system-wide MAC (SELinux); a single shared uid for sessions. Landlock is enabled and used only by the experimental `wsandbox`.
15. No persistent/encrypted storage, signed updates, rollback, recovery.
16. Kernel lacks cgroups, binderfs, overlayfs, FUSE, netfilter, TUN, DRM: blocks Android compat, per-app network, graphics. `tools/wrath test kconfig` lists these as GAPs (14 tracked; VMAP_STACK became a REQUIRE check in 1.3-dev, DEBUG_LIST was added as a target).
17. A `sit0` tunnel device exists (default option); hidden in the privacy report only.
18. wrathinit sets `icmp_echo_ignore_all=1` (deliberate; breaks ping to the guest).
19. With no entropy source, `--net` refuses to enable networking ("staying OFFLINE") instead of using a predictable MAC; hostname falls back to `wrath-000000` with a warning.
20. Termux cannot boot a kernel natively; QEMU there is software emulation, slow.
21. DHCP is attempted once at boot (`udhcpc -n`): if no server answers, udhcpc exits and wrathinit does not retry, so networking stays unconfigured until reboot. After a successful lease, udhcpc stays running and renews it (CI-tested).
