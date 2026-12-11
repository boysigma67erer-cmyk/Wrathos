# Testing

Rule: "tested" means a test was executed and its result observed. Written-but-unrun tests are listed as such.

## Executed in 1.2 (x86-64 Linux sandbox, root, no QEMU)
| Suite | Command | Result at time of writing |
|---|---|---|
| Host suite (all of the below) | `sh tests/host-tests.sh` | 21 passed, 0 failed, 0 skipped |
| wrathinit unit checks (real `src/wrathinit.c`, libc calls shimmed; scratch dir) | in host suite | 27/27 |
| wrathinit PID-1 behaviour (real main loop as PID 1 of a throw-away pid namespace on a pty: signals, zombies, admin parsing, shutdown) | in host suite (needs root + `unshare`; SKIPPED otherwise) | 14/14, repeated 5× |
| Same suites against the ORIGINAL 1.1 source | one-off | **failed**: 9/27 unit and 5/13 PID-1 checks, race test failed at trial 0 — these are the bugs fixed in 1.2 |
| Bare-kernel logic `bare/wlib.h` under ASan/UBSan | in host suite | 64/64 |
| Bare kernel cross-compile (clang, aarch64-none-elf, `-Wall -Wextra -Werror`) | in host suite (skipped without clang+lld) | builds; no undefined symbols; vector table 2 KiB-aligned (disassembly inspected) |
| Kernel config static checks | `sh tools/wrath test kconfig` | pass; 14 GAPs are reported, not hidden |
| initramfs lint + byte-exact round-trip | `python3 tools/initramfs.py check|roundtrip initramfs.cpio.gz` | pass |
| Script syntax | in host suite | pass |

Test technique caveat: host tests compile the real source against shims; they prove logic and signal handling, **not** that the AArch64 binary behaves identically on a real kernel. Unit tests were also written *after* reading the code; they were first run against the unmodified source to confirm they detect the bugs.

## Written, NOT executed (need `qemu-system-aarch64`, network or a toolchain)
| Test | Why not run |
|---|---|
| `tests/boot-test.sh` (boot + in-guest selftest, 22 checks) | no QEMU. The 1.1 pass is not reproduced. |
| `tests/net-test.sh` (DHCP address 10.0.2.15, default route, DNS, MAC) | no QEMU |
| `tests/bare-test.sh` (boots `bare/wrath-core.elf`: calc, fs, peek alignment, `fault` recovery, poweroff) | no QEMU; also needs a rebuilt ELF |
| `build.sh` full rebuild | no network, no AArch64 gcc/libc |
| `.github/workflows/ci.yml` | not pushed to GitHub |
| `run.bat` | no Windows |

## Not started
Android emulator/Cuttlefish and CTS/VTS (need an AOSP build on a large x86-64 host, see ARCHITECTURE.md); physical-device tests (no supported device; never automated); hardware tests (display, touch, camera, audio, battery, Wi-Fi, Bluetooth, cellular, sensors); performance/battery/thermal benchmarks; app, permission, update and recovery tests (the components do not exist); Termux verification.

## Running it
`tools/wrath test all` = kconfig + initramfs + host + boot. `tools/wrath test net|bare` run the QEMU-only extras. On Termux: `tools/wrath doctor` first; QEMU there is software emulation and slow (`WRATH_TIMEOUT_SCALE=4`).
