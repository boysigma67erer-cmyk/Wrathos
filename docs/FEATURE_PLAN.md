# WrathOS 1.3+ feature plan, classification and roadmap

Rules for this plan: no feature is listed as available unless it exists and was tested (status says which). A feature that cannot be done safely on the current QEMU/Linux lab is classified **Future architecture** and the limit is named. Nothing here is a promise of dates.

Classes: **Stable candidate** (small, testable now) · **Experimental** (isolated, labelled, off by default) · **Future architecture** (needs kernel options, a new layer, or hardware that the lab does not have) · **Not recommended** (conflicts with the project's privacy/security goals).
The nine attributes per feature: **Purpose · User benefit · Dependencies · Architecture impact · Security · Privacy · Risk · Test method · Priority.**

## Implemented in milestone 1 (branch `dev/1.3-m1`)

**`secaudit` — Wrath Security Center (CLI)** · Stable candidate · *Status: host-tested on fixtures (63 checks incl. fail cases); in the CI guest: pass=61 warn=2 fail=0.*
Purpose: check the live system against the hardening wrathinit promises. · Benefit: a user or CI can see which protection is missing and how to fix it; exit status 1 on FAIL. · Dependencies: BusyBox `find awk grep cut`; reads `/proc`, `/sys`. · Architecture: one overlay script, no daemon, no new privileges. · Security: read-only; runs as the unprivileged user. · Privacy: prints no secrets; shows the DNS server in use. · Risk: Low (false PASS if a path is missing: missing sysctls are reported as INFO, never as PASS). · Test: fixture trees via `WRATH_PROC/WRATH_SYS/WRATH_FSROOT`, plus `selftest` and `boot-test` in QEMU. · Priority: done.

**`sysinfo` — system monitor** · Stable candidate · *host-tested on fixtures; runs in the CI guest (selftest checks it).*
Purpose: hostname, kernel, uptime, load, CPU, memory, processes, disks, NICs, tmpfs usage, health verdict (low memory, high load, full scratch space). · Benefit: first look when something is slow. · Dependencies: `/proc`, `/sys`, `df`. · Architecture: overlay script. · Security/Privacy: read-only, local only. · Risk: Low. · Test: fixtures incl. low-memory and high-load cases. · Priority: done.

**`privacy` report (rewritten)** · Stable candidate · values are derived, not asserted (see AUD-06).

**Christmas Edition (`theme=christmas`, `run.sh --christmas`, `theme` command, `xmas`)** · Stable candidate (presentation only) · *host-tested; `tests/theme-test.sh` passes in CI for both themes.*
Purpose: seasonal startup scene: the existing WRATH banner unchanged (first five lines of `/etc/motd`, printed by `head`), an original mascot with a Santa hat, a greeting, about one second of snowfall on a colour terminal, a green/red prompt. · Benefit: fun, no cost. · Dependencies: none beyond the shell. · Architecture: `/etc/wrath-theme.sh` and `/bin/xmas`, sourced from `/etc/profile`; `wrathinit.c` knows nothing about themes (a host test greps for that). · Security: no change to sysctls, mounts, networking or permissions (host test greps the theme files for such commands; the in-guest test requires the selftest and `secaudit` to pass in both themes). · Privacy: none. · Risk: Very low. Opt-in; `theme standard` reverts. Plain output when piped, `NO_COLOR`, or `TERM=dumb`. · Priority: done. *The mascot is an original drawing, not the Android robot; the owner may replace it with their own art (`overlay/bin/xmas`).*

## Proposed next

**Network diagnostics (`netdiag`)** · Stable candidate · Purpose: show address, route, DNS, MAC, DHCP events (`/run/udhcpc.events`) and test name resolution. · Dependencies: `ip`, `nslookup`, needs `net=on`. · Security: read-only; sends one DNS query to the configured resolver. · Privacy: the query is visible to the resolver (state it). · Risk: Low. · Test: host fixtures + `net-test.sh`. · Priority: High (milestone 2).

**DNS modes (`dns=`: default, custom, `dns=off`)** · Experimental · Purpose: let the user choose no resolver at all. · Architecture: small change in wrathinit. · Privacy: improves it. · Risk: Low-Medium (a bug could break name resolution). · Test: unit tests, `net-test`. · Priority: Medium. **Private DNS (DoT/DoH)** · Future architecture: needs a TLS client in the image (a new dependency and attack surface) — research first.

**Network kill switch / firewall rules** · Future architecture · needs netfilter (kernel gap, `GAP target NETFILTER`); until then "offline by default" is the only network control.

**WrathGuard (integrity/behaviour watcher)** · Experimental · Purpose: re-run `secaudit` periodically and report drift (for example a sysctl changed in an `admin` session). · Dependencies: cron-like loop in the shell or a tiny C helper. · Security: a watcher in the same trust domain as root cannot defend against root; it is for detecting mistakes, not attackers. State this plainly. · Privacy: local logs in RAM only. · Risk: Medium (noise, false assurance). · Test: fixtures with injected drift. · Priority: Low.

**Wrath Recovery** · Future architecture · A recovery shell in RAM-only is just the existing `admin` shell; real recovery needs persistent storage, signed images and a boot chain (verified boot). Not started; do not call the `admin` shell a recovery system.

**Wrath Sandbox** · Future architecture · Purpose: run an untrusted program with fewer rights. Needs Landlock and/or namespaces and seccomp helpers: `SECURITY_LANDLOCK` is a kernel gap, `USER_NS` is deliberately off. Experimental prototype possible with seccomp via a small C launcher after Landlock is enabled. Risk: High until tested; do not market it as isolation.

**Wrath Package Manager (`wpm`)** · Future architecture (research doc first) · A RAM-only system has nothing to install onto; a package format needs persistent storage, signatures and a trust root (keys). Do not ship an installer that downloads unsigned code. The first useful step is a design document and a signature-verification prototype, not a downloader.

**Developer tools** · Stable candidate · `tools/wrath` already runs doctor/test/audit; planned: `wrath test tools` (the new fixture tests), a `wrath explain <check>` that prints the rationale of each `secaudit` check. Risk Low.

**Persistent encrypted storage** · Future architecture · needs `DM_CRYPT`, a block device, key handling (passphrase prompt, no key in the repo). High value for a phone OS, High risk (data loss, weak KDF). Test in QEMU with a throw-away disk image only.

**Android compatibility groundwork** · Future architecture · Binder/binderfs, cgroups, overlayfs, FUSE, TUN, DRM are kernel gaps listed by `tools/wrath test kconfig`. Enabling them in the lab does not make an Android image; see `docs/platform/` and `WRATHOS_BUILD_READINESS.md` (AOSP-first is a recommendation awaiting the owner's confirmation). Priority: after the owner decisions.

**Multi-architecture** · Experimental research · see `docs/MULTIARCH.md`.

## Not recommended
- **Telemetry, crash-report upload, usage analytics, accounts, "cloud sync"** — contradict the no-telemetry rule.
- **Automatic updates from an unsigned or unauthenticated source** — would turn a network attacker into root.
- **A numeric "security score" or "AI security rating"** — invented precision; `secaudit` reports each check separately.
- **Hiding the `admin` shell or giving `admin` a password prompt in the same boot args** — the command line is the trust root; a prompt adds nothing without verified boot.
- **Claiming device support, Android compatibility, or "unbreakable" security** — not demonstrated.

## Roadmap
**1.3 (this branch, PR #1):** audit fixes, kernel allocator/stack hardening, Security Center + system monitor + honest privacy report, opt-in Christmas Edition, tests wired into CI. CI is green; waiting for the owner's review. Next in 1.3: `DEBUG_LIST` (OPN-01).
**1.4:** networking and privacy (`netdiag`, DNS modes, IPv6 link-local flush fix, console-EOF back-off), recovery/sandbox/package-manager design documents, Landlock/netfilter/cgroups enabled in the lab one option at a time, `wrath explain`, WrathGuard prototype, multi-arch build groundwork (x86_64 first).
**1.5:** encrypted persistent storage in QEMU, signed-image prototype, first Cuttlefish/AOSP evidence if the owner confirms AOSP-first and provides a build host.
Owner decisions still needed: copyright-holder wording (`NOTICE.md`), confirm or reject AOSP-first, name a non-primary test device, build-machine budget, enable GitHub private vulnerability reporting, whether CI may publish binaries (explicit approval required).
