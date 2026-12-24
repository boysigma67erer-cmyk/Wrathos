# WrathOS 1.3 audit ledger (milestone 1, branch `dev/1.3-m1`)

Scope: an independent re-check of the 1.2 findings against the current files, then new findings from reading `run.sh`, `src/wrathinit.c`, `bare/`, `overlay/`, `kernel.config`, `tools/`, `tests/` and the CI workflows. Nothing here is claimed fixed unless a test that **failed before and passes after** is named; anything only CI can verify is marked **UNTESTED (CI)** until a CI run proves it. Git history of `main` shows no regression of any 1.2 fix (`7b67b8a`, CI green, no commits by anyone else).

Status words: **FIXED** (verified by a named test), **FIXED, UNTESTED (CI)** (change made, only a QEMU/CI run can prove it), **OPEN** (confirmed or suspected, not fixed), **DESIGN** (deliberate trade-off, documented).

## Fixed in 1.3-dev

| ID | Sev. | Where | Evidence (how it was reproduced) | Impact | Fix | Verification |
|---|---|---|---|---|---|---|
| AUD-01 | Medium | `run.sh` | `TERM="xterm admin" sh run.sh` put `TERM=xterm admin` into the kernel `-append` string (shown with a stub qemu): the word `admin` became a separate boot argument. | A hostile or careless environment variable could request the root shell (`admin`) in the guest. Needs control of the launcher's environment, so Medium. | `TERM` is restricted to `[A-Za-z0-9_.+-]`, otherwise `xterm-256color`. | `tests/run-sh-test.sh`: 3 of 4 new cases failed on the old `run.sh`, all pass now. |
| AUD-02 | Low | `bare/wlib.h` `w_split` | `a b c d e f` with max 3 gave `av[2] = "c d e f"` (last token swallowed the rest). | `write`/`echo` in wrath-core silently merged or lost words. | Each token is NUL-terminated; extra tokens are dropped; `kernel.c` allows 64 words (a 127-char line holds at most 64). | `tests/host/unit_bare.c`: new split tests (one failed before), 66 checks pass. |
| AUD-03 | Low | `src/wrathinit.c` `valid_dns` | `dns=dead`, `....`, `1.2.3`, `999.999.999.999`, `1.1.1.1.1` were accepted and written to `resolv.conf`. | Broken DNS with no error; a malformed value could mask the privacy default. | `inet_pton` for IPv4/IPv6; the all-zero address is refused; the default is kept with a message. | `unit_wrathinit.c`: 2 new tests failed on the old source, pass now. |
| AUD-04 | Low | `src/wrathinit.c` | `cmdline[1024]` while arm64 `COMMAND_LINE_SIZE` is 2048: a late `admin` or `net=on` was cut off (test appends the argument at byte ~1790). | Fails closed (argument ignored), but a user's `net=on` could be silently lost. | Buffer is 2048. | `unit_wrathinit.c` `karg-sees-late-arguments-on-a-long-command-line` (failed before). |
| AUD-05 | Low | docs / banner | `/etc/motd` said 1.1, `wrathinit` 1.2, `tools/wrath` 1.2. | Users cannot tell what they run. | `VERSION` file = `1.3-dev`; all three agree. | host-tests step "VERSION, /etc/motd, wrathinit and tools/wrath agree". |
| AUD-06 | Low | `overlay/bin/privacy` | Printed fixed claims ("hostname random", "no disks") whatever the state; counted only `/dev/vd*`; contained a stray `cat address`. | A privacy report that cannot say "no" is misleading. | Rewritten: every line derived from `/proc`, `/sys`, the mount table. | `tests/host/test_tools.sh`: claims flip when the fixture changes. |
| AUD-07 | Low | `overlay/bin/help` | Free-text list with a question mark ("nano?") and `ping`, which an unprivileged user cannot use here. | Wrong guidance. | Text rewritten; `selftest` now checks that every command it names exists. | host test (WrathOS commands); in-guest `help-names-exist` / `help-shell-tools-exist` are **UNTESTED (CI)**. |
| KRN-1 | Medium | `kernel.config` | `CONFIG_SLUB_TINY=y` (the "minimal memory" allocator) makes `SLAB_FREELIST_RANDOM`/`HARDENED` unavailable (`depends on !SLUB_TINY`). | Heap-exploit mitigations were absent, whatever `init_on_free=1` and `slab_nomerge` did. | `SLUB_TINY` off; `SLAB_FREELIST_RANDOM=y`, `SLAB_FREELIST_HARDENED=y`. | `tests/kconfig-check.sh` now REQUIRES them (and fails when simulated away). **UNTESTED (CI)**: resolved config and boot. |
| KRN-2 | Low | `kernel.config` | `SLAB_MERGE_DEFAULT=y`; `slab_nomerge` came only from `run.sh`. | Hardening depended on the launcher passing the argument. | `SLAB_MERGE_DEFAULT` off. | REQUIRE-n check; **UNTESTED (CI)**. |
| KRN-3 | Low | `kernel.config` | `LEGACY_TIOCSTI=y`. | A process could inject keystrokes into another's terminal. | Off. | REQUIRE-n check; **UNTESTED (CI)**. |
| KRN-4 | Medium | `kernel.config` | `VMAP_STACK` not set (CI printed `GAP target VMAP_STACK`). | No guard pages around kernel stacks: a stack overflow corrupts neighbouring memory instead of faulting. | `VMAP_STACK=y`. | REQUIRE-y check; **UNTESTED (CI)**. |
| KRN-5 | Low–Med | `kernel.config` | `UNMAP_KERNEL_AT_EL0`, `ARM64_SW_TTBR0_PAN`, `ARM64_E0PD`, `RODATA_FULL_DEFAULT_ENABLED` were explicitly off. | Missing Meltdown-class and user-access protections on CPUs that need them; the guest CPU is Cortex-A72. | All on. | REQUIRE-y checks; **UNTESTED (CI)**. If one breaks the boot, `tests/boot-test.sh` fails and the options can be bisected. |

If KRN-1..5 cause a CI failure, that is information, not a reason to hide the change: the fix is to bisect the options, not to delete the REQUIRE checks.

## Open (confirmed in the code unless stated; not fixed in milestone 1)

| ID | Sev. | Where | Observation | Next step |
|---|---|---|---|---|
| OPN-01 | Low | `kernel.config` | `LEGACY_PTYS=y`, `SWAP=y`, `NAMESPACES=y`, `IPV6=y` remain. `DEBUG_LIST` is written as off but may be forced on by `BUG_ON_DATA_CORRUPTION`; the resolved value is not known (now printed as a target by `kconfig-check`). | Read the CI resolved-config line, then decide per option. |
| OPN-02 | Low | `overlay/etc/udhcpc.script` | `ip addr flush dev` on a new lease also flushes the IPv6 link-local address (not reproduced; no QEMU here). | Milestone 2 (networking): prefer `ip -4 addr flush`. |
| OPN-03 | Info | `src/wrathinit.c` | Default resolver 9.9.9.9 over clear-text UDP/53; DNS from DHCP is ignored on purpose. Third-party visibility of every name. | Documented in `PRIVACY.md`; `secaudit` prints an INFO line. Private DNS (DoT) is a research item. |
| OPN-04 | Low | `src/wrathinit.c` | If the console reaches EOF, the shell respawn loop runs once per second forever (no back-off). | Milestone 2. |
| OPN-05 | Low | system | No `RLIMIT_NPROC`, no cgroups: a fork bomb can exhaust RAM (tmpfs sizes are capped). | Needs cgroups (kernel gap) or per-session rlimits in `wrathinit`. |
| OPN-06 | Info | `.github/workflows` | Third-party actions are pinned by major tag, not by commit SHA; permissions are read-only except `release.yml`. | Pin by SHA (needs the real SHAs, which need network access to verify). |
| OPN-07 | Design | boot | The kernel command line is the trust root: unrecognised `X=Y` arguments become init environment; `admin` = root shell; no verified boot. | Documented. Fix = verified boot (future architecture). |
| OPN-08 | Design | `bare/` | wrath-core runs with the MMU off, the bump allocator never frees, no stack guard, `peek`/`hexdump` read any address by design. | Documented in `KNOWN_ISSUES.md` (item 11). |
| OPN-09 | Design | `icmp_echo_ignore_all=1` | The guest does not answer ping. Deliberate. | Documented. |
| OPN-10 | Info | repo | The committed `Image` and `init` inside `initramfs.cpio.gz` are old builds; only CI builds are current. Publishing CI binaries needs an explicit decision from the owner. | Owner decision. |

## What the new in-guest audit means

`secaudit` reports the state of the running system (privileges, boot arguments, sysctls, mount options, storage, setuid/world-writable files, listening sockets, MAC, CPU vulnerability status). It is a **read-only state check**, not proof of security: a PASS means "this setting has this value now". It has 49 PASS lines on a correct fixture and each check was shown to fail on a broken fixture (`tests/host/test_tools.sh`, 63 checks). Its behaviour in a real guest is **UNTESTED until CI** (`tests/boot-test.sh` prints its output into the log; `selftest` requires `fail=0`).
