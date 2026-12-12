# Component status (WrathOS 1.2, updated 2026-12-12 after the first CI runs)

Classification (from the project directive): **1** implemented and working · **2** partially implemented · **3** prototype · **4** not implemented · **5** blocked by missing hardware or development infrastructure.

"Evidence" says what was actually executed. A feature is never listed as tested because code for it exists.

## Where the evidence comes from
- **Host tests** (`sh tests/host-tests.sh`): run in the sandbox where 1.2 was written, and again on GitHub Actions (ubuntu-24.04).
- **CI run 1** — `48891594625`, commit `33c5d6b`: full rebuild from source OK; boot + 22-check selftest PASS; networking 5/5 PASS; bare-kernel test FAILED because of a CI bug (plain `make` reused the stale committed ELF; the test's staleness check caught it).
- **CI run 2** — `48892547593`, commit `c493eab` (CI fixed to `make -C bare clean all`): everything green, including the bare-kernel test, 14/14 checks.
- CI used QEMU `virt` arm64 on an x86-64 runner (software emulation). **Nothing has been run on a phone, on Termux, or on any physical hardware.**
- **Committed binaries are still OLD.** `Image`, the `init` inside `initramfs.cpio.gz`, and `bare/wrath-core.elf` in this repository were not rebuilt in the sandbox. The CI-built replacements exist only as the `wrathos-build` workflow artifact of each run; the sandbox that produced this document could not download artifacts. Download that artifact on a device that can, or rebuild with `build.sh`.

| Component | Class | Evidence / what is missing |
|---|---|---|
| Linux 6.6 kernel (QEMU `virt`, arm64), as **rebuilt by CI** | 1 (VM scope) | Rebuilt from source (about 4 min on a GitHub runner), booted in QEMU, 22/22 in-guest selftest (run 2). The **committed** `Image` is the old 1.1 build. |
| `kernel.config` hardening (stack protector, SYN cookies, kstack offset) | 2 | `build.sh` checks the *resolved* config and aborts if a REQUIRE option vanished; it passed in CI, so the options survive `olddefconfig`. Their runtime effect is not asserted by the in-guest selftest yet. `core_pattern` hardening is a no-op on this kernel (CONFIG_COREDUMP is off). |
| `wrathinit` (PID 1) | 1 (VM scope) | CI-built init boots, drops to uid 1000, passes the selftest, handles the power menu and clean shutdown (boot-test). Host-tested: 27 unit + 14 PID-1 tests. **Fixes checked only on the host, not in a booted guest:** `admin=0`, Ctrl-C, shutdown-signal race, invalid `dns=`. |
| `init` binary inside the committed `initramfs.cpio.gz` | 2 | **Old build** (pre-1.2 `wrathinit`; only the `udhcpc.script` mode was fixed in that archive). The CI-built archive is assembled by `build.sh` from the current `src/wrathinit.c` (I could not download and inspect that artifact myself). |
| Static BusyBox 1.36.1 userland | 1 (as built) | Rebuilt by CI; works. Source tarball hashes are recorded but **not pinned** (see KNOWN_ISSUES). |
| initramfs packaging | 1 | `tools/initramfs.py check` + round-trip pass on the committed and the CI-built archive; modes set explicitly in `build.sh`. |
| Networking (`--net`: DHCP, random MAC, DNS) | 1 (QEMU user-net only) | CI net-test 5/5: address `10.0.2.15/24`, default route via `10.0.2.2`, DNS, locally-administered MAC. Not tested: real Wi-Fi/Ethernet, `dns=` override in a guest, IPv6. |
| `build.sh` (rebuild kernel + initramfs from source) | 1 | Ran end to end on a GitHub runner (twice). Not pinned to source hashes; one run saw a transient HTTP 429 from the source host that curl's retry recovered from. |
| CI workflow | 1 | Ran twice. It found a real bug in itself on the first run (stale ELF), fixed. Artifacts only; binaries are not committed back. |
| `bare/` bare-metal AArch64 kernel (`wrath-core`) | 3 | Rebuilt by CI with `aarch64-linux-gnu-gcc` and run in QEMU: 14/14 checks (negative calc, fs, alignment check, deliberate CPU exception recovered, poweroff). Logic also unit-tested (64 checks, ASan/UBSan). Still a toy kernel: UART shell and RAM fs only. The committed `wrath-core.elf` is the old 0.1 build. |
| Launcher, notifications, quick settings, Settings app | 4 | Nothing exists. |
| Built-in apps (browser, files, camera, phone, …), App Store | 4 | Nothing exists. |
| Permission model, Privacy Center, app sandboxing per app | 4 | Only a single unprivileged uid + no_new_privs for the shell session. |
| Encrypted storage, verified boot, signed/rollback-safe updates, recovery | 4 | Nothing exists. Do not ship to any device without these. |
| Android app compatibility | 4 / 5 | Needs an AOSP build (400 GB disk, 64 GB RAM per source.android.com) on a remote builder. See ARCHITECTURE.md. |
| Linux app compatibility on a phone | 4 | Not started. |
| Any physical phone | 5 | No supported device. Never tested on hardware. See DEVICE_COMPATIBILITY.md. |
| WrathAI | 4 | Directive only; **no code exists**. Resumed by the owner's decision on 2026-12-12 (earlier "paused" status was a misreading of the OS directive). |

## Fixed in 1.2

| Area | Bug | How it was found | Verified where |
|---|---|---|---|
| `wrathinit` | `admin=0` (or any `admin=`) granted a root shell | PID-1 test failed on the original source | host only |
| `wrathinit` | Ctrl-C could not interrupt anything (SIGINT ignored, inherited through exec) | `SigIgn=2` in `/proc` of the session | host only |
| `wrathinit` | Lost shutdown signal at the power menu; orphan zombies at the menu | 40-trial randomized race test failed at trial 0 on the original | host only |
| `wrathinit` | `dns=` / empty value wrote an empty `nameserver` | unit test | host only |
| `wrathinit` | Predictable MAC/hostname if `getrandom` failed | unit test | host only |
| `wrathinit` | Redirect/source-route hardening applied only to `conf/all` (ineffective for existing interfaces) | unit test | host only |
| `wrathinit` | Printed "[net] ON" even when DHCP failed | unit test | host; DHCP success path also in CI |
| initramfs | `/etc/udhcpc.script` not executable → no IP address, ever | `tools/initramfs.py check` | CI net-test (address obtained) |
| `kernel.config` | Stack protector, SYN cookies, kernel-stack offset randomization silently off; hostname string "scratchos" | `tests/kconfig-check.sh` (new checks derived from what `wrathinit` writes to `/proc/sys`) | resolved config in CI |
| `run.sh`/`run.bat` | Unknown options silently ignored; `run.bat` lacked `randomize_kstack_offset=on` | review + tests with a stub qemu | `run.sh` in CI; `run.bat` untested |
| `bare/` | `calc` could not take negative numbers; hex letters accepted in decimals; RAM-fs name collisions, leak on rewrite, NULL data after out-of-memory; no exception vectors (any fault hung silently) | probe built from the original helpers, then unit tests | host + QEMU in CI |
| CI | `make -C bare` silently reused the stale committed ELF | CI run 1 | CI run 2 |
