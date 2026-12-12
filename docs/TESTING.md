# Testing

Rule: "tested" means a test was executed and its result observed. Written-but-unrun tests are listed as such.

## Executed on GitHub Actions (ubuntu-24.04 runner, QEMU `virt` arm64 in software emulation)
| Suite | Command | Result |
|---|---|---|
| Host suite (21 steps) | `sh tests/host-tests.sh` (CI job `host`, via sudo) | 21 passed, 0 failed, **0 skipped** (runs 1 and 2) |
| Full rebuild from source | `./build.sh` (CI job `build`) | OK, about 4 minutes. Resolved kernel config passes all REQUIRE checks |
| Boot + in-guest selftest | `bash tests/boot-test.sh` | **22/22**, clean power-off (run 2; also run 1) |
| Networking over QEMU user-net | `bash tests/net-test.sh` | **5/5**: `10.0.2.15/24`, default route `10.0.2.2`, DNS `9.9.9.9`, locally-administered MAC, init reports "ON" |
| Bare-metal kernel in QEMU | `bash tests/bare-test.sh` | **14/14** in run 2 (negative calc, overflow/div-by-zero, RAM fs, name-length check, peek alignment, `fault` exception recovered with fs intact, poweroff). Run 1 FAILED: CI had reused the stale committed ELF; fixed in `ci.yml` |
Run ids and commits: see STATUS.md. Not seen: the artifact contents (the sandbox could not download them).

## Executed in the development sandbox (x86-64 Linux, root, no QEMU)
| Suite | Result |
|---|---|
| `sh tests/host-tests.sh` | 21 passed, 0 failed, 0 skipped |
| wrathinit unit checks (real `src/wrathinit.c`, libc calls shimmed) | 27/27 |
| wrathinit PID-1 behaviour (real main loop as PID 1 of a throw-away pid namespace on a pty) | 14/14, repeated 5× |
| Same suites against the ORIGINAL 1.1 source | **failed**: 9/27 unit and 5/13 PID-1 checks; race test failed at trial 0 — the bugs fixed in 1.2 |
| `bare/wlib.h` logic under ASan/UBSan | 64/64 |
| Bare kernel cross-compile (clang, aarch64-none-elf, `-Werror`) | builds, no undefined symbols |

Technique caveat: host tests compile the real source against shims; they prove logic and signal handling, not behaviour on a real kernel. The 1.2 fixes `admin=0`, Ctrl-C, the shutdown-signal race and invalid `dns=` are **not** asserted by any in-guest test yet (the selftest does not cover them).

## Written, NOT executed anywhere
| Test | Why not run |
|---|---|
| `run.bat` (Windows launcher) | no Windows |
| Any test on Termux / ARM hardware | no device available to the author of 1.2 |

## Not started
Android emulator/Cuttlefish and CTS/VTS (need an AOSP build on a large x86-64 host, see ARCHITECTURE.md); physical-device tests (no supported device; never automated); hardware tests (display, touch, camera, audio, battery, Wi-Fi, Bluetooth, cellular, sensors); performance/battery/thermal benchmarks (no boot-time or speed numbers exist); app, permission, update and recovery tests (the components do not exist); in-guest tests for the 1.2 hardening.

## Running it
`tools/wrath test all` = kconfig + initramfs + host + boot. `tools/wrath test net|bare` run the QEMU-only extras. On Termux: `tools/wrath doctor` first; QEMU there is software emulation and slow (`WRATH_TIMEOUT_SCALE=4`).
