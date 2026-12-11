# Component status (WrathOS 1.2, 2026-12-12)

Classification (from the project directive): **1** implemented and working · **2** partially implemented · **3** prototype · **4** not implemented · **5** blocked by missing hardware or development infrastructure.

"Evidence" says what was actually executed. A feature is never listed as tested because code for it exists. **No QEMU boot of any kind was possible in the environment where 1.2 was produced** (no `qemu-system-aarch64`, no AArch64 userspace toolchain, no network), so everything that needs a booted guest is listed as *unverified in 1.2*.

| Component | Class | Evidence / what is missing |
|---|---|---|
| Linux 6.6 kernel `Image` (QEMU `virt`, arm64) | 2 | 1.1 release notes report boot + 22-check selftest; **not reproduced in 1.2**. The shipped `Image` predates every `kernel.config` change below. |
| `kernel.config` hardening (stack protector, SYN cookies, kstack offset) | 2 | Options added to `kernel.config`; static check `tests/kconfig-check.sh` passes. Not built: whether they survive `make olddefconfig` is unverified (`build.sh` now checks the *resolved* config and fails if a REQUIRE option vanished). |
| `wrathinit` (PID 1) source | 2 | 1.2 fixes below. Tested on the host: 27 unit checks + 14 PID-1 behaviour tests (real source, pid namespace). Never run as PID 1 of a real guest. |
| `init` binary inside `initramfs.cpio.gz` | 2 | **Old build** (pre-1.2 `wrathinit`). Needs an AArch64 rebuild (`build.sh`). |
| Static BusyBox 1.36.1 userland | 1 (as shipped) | Unchanged from 1.1. Source/hash not pinned in `build.sh` (see KNOWN_ISSUES). |
| initramfs packaging | 2 | Repacked: only change is `etc/udhcpc.script` 0644→0755 (verified byte-level: 2 bytes differ). `tools/initramfs.py check` lints ownership/setuid/world-writable/required executables. |
| Networking (`--net`: DHCP, random MAC, DNS) | 2 | Root cause of "DHCP never works" fixed (script not executable; init always printed "ON"). Logic unit-tested on the host. `tests/net-test.sh` written, **never run**. |
| `build.sh` (rebuild kernel+initramfs from source) | 2 | Rewritten, `bash -n` only. **Never run** (needs network, AArch64 cross-gcc, ~GBs of disk). |
| CI workflow | 2 | Written, never run on GitHub. |
| `bare/` bare-metal AArch64 kernel (`wrath-core`) | 3 | Logic (`wlib.h`) unit-tested on host with ASan/UBSan (64 checks); cross-compiles cleanly with clang (aarch64, no undefined symbols; vector table alignment inspected in the disassembly). **Never executed** on QEMU or hardware. Shipped `wrath-core.elf` is the old, untouched build. |
| Launcher, notifications, quick settings, Settings app | 4 | Nothing exists. |
| Built-in apps (browser, files, camera, phone, …), App Store | 4 | Nothing exists. |
| Permission model, Privacy Center, app sandboxing per app | 4 | Only a single unprivileged uid + no_new_privs for the shell session. |
| Encrypted storage, verified boot, signed/rollback-safe updates, recovery | 4 | Nothing exists. Do not ship to any device without these. |
| Android app compatibility | 4 / 5 | Needs an AOSP build (400 GB disk, 64 GB RAM per source.android.com) on a remote builder. See ARCHITECTURE.md. |
| Linux app compatibility on a phone | 4 | Not started. |
| Any physical phone | 5 | No supported device. Never tested on hardware. See DEVICE_COMPATIBILITY.md. |
| WrathAI | paused | Per the OS directive; untouched. |

## Fixed in 1.2 (source level; the first three need a rebuild to reach the shipped binaries)

| Area | Bug | How it was found |
|---|---|---|
| `wrathinit` | `admin=0` (or any `admin=`) granted a root shell | PID-1 test failed on the original source |
| `wrathinit` | Ctrl-C could not interrupt anything (SIGINT ignored, inherited through exec) | `SigIgn=2` in `/proc` of the session |
| `wrathinit` | Lost shutdown signal at the power menu; orphan zombies at the menu | 40-trial randomized race test failed at trial 0 on the original |
| `wrathinit` | `dns=` / empty value wrote an empty `nameserver` | unit test |
| `wrathinit` | Predictable MAC/hostname if `getrandom` failed | unit test |
| `wrathinit` | Redirect/source-route hardening only applied to `conf/all` (ineffective for existing interfaces); core pattern left as default | unit test |
| `wrathinit` | Printed "[net] ON" even when DHCP failed | unit test |
| initramfs | `/etc/udhcpc.script` not executable → no IP address, ever | `tools/initramfs.py check` |
| `kernel.config` | Stack protector, SYN cookies, kernel-stack offset randomization silently off (Known Issue #1); hostname string "scratchos" | `tests/kconfig-check.sh` (new checks derived from what `wrathinit` writes to `/proc/sys`) |
| `run.sh`/`run.bat` | Unknown options silently ignored; `run.bat` lacked `randomize_kstack_offset=on` | review + tests with a stub qemu |
| `bare/` | `calc` could not take negative numbers; hex letters accepted in decimals; RAM-fs name collisions, memory leak on rewrite, NULL data after out-of-memory; no exception vectors (any fault hung silently) | probe built from the original helpers, then unit tests |
