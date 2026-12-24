# Testing

Rule: "tested" means a test was executed and its result observed. Written-but-unrun tests are listed as such.

## Executed on GitHub Actions (ubuntu-24.04 runner, QEMU `virt` arm64 in software emulation)
| Suite | Command | Result |
|---|---|---|
| Host suite | `sh tests/host-tests.sh` (CI job `host`, via sudo) | 25 passed, 0 failed, **0 skipped** (run `48962975203`; 21 steps in runs 1-2). Includes `tests/build-fetch-test.sh` (hash pinning logic against local mirrors) |
| Full rebuild from source | `./build.sh` (CI job `build`) | OK from the pinned official tarballs. Resolved kernel config passes all REQUIRE checks |
| Reproducible build | CI job `reproducible` | Two clean builds on one runner (same path, `SOURCE_DATE_EPOCH=0`) give identical `Image` and `initramfs.cpio.gz`: run `49042664719`. That check cannot see inode/device numbers, and the `initramfs.cpio.gz` of the `build` job (`4f824c5f…`) differed from the one in the `reproducible` job (`42731780…`) for the same commit. Fix: `tools/initramfs.py normalize` in `build.sh`. CI job `cross-job-reproducibility` now compares the two jobs: identical `Image` (`22b18c75…`) and `initramfs.cpio.gz` (`9351d20d…`) in run `49063745206`. Not verified across build paths, toolchain versions or distributions. |
| Upstream source hashes | CI job `source-hashes` | linux-6.6.tar.xz and busybox-1.36.1.tar.bz2: each hash agreed by 3 sources |
| Boot + in-guest selftest | `bash tests/boot-test.sh` | **22/22**, clean power-off (run 2; also run 1) |
| Networking over QEMU user-net | `bash tests/net-test.sh` | **8/8** (run `48962975203`): `10.0.2.15/24`, default route `10.0.2.2`, DNS `9.9.9.9`, locally-administered MAC, init reports "ON", udhcpc stays running, `bound` event logged, forced renewal (`SIGUSR1`) logs `renew` (5/5 in runs 1-2) |
| Bare-metal kernel in QEMU | `bash tests/bare-test.sh` (twice: committed clang-built ELF before rebuild, then the gcc rebuild) | **14/14** both times in run `48962975203`; 14/14 in run 2 (negative calc, overflow/div-by-zero, RAM fs, name-length check, peek alignment, `fault` exception recovered with fs intact, poweroff). Run 1 FAILED: CI had reused the stale committed ELF; fixed in `ci.yml` |
Run ids and commits: see STATUS.md. Not seen: the artifact contents (the sandbox could not download them).

## Executed in the development sandbox (x86-64 Linux, root, no QEMU)
| Suite | Result |
|---|---|
| `sh tests/host-tests.sh` | 25 passed, 0 failed, 0 skipped |
| wrathinit unit checks (real `src/wrathinit.c`, libc calls shimmed) | 27/27 |
| wrathinit PID-1 behaviour (real main loop as PID 1 of a throw-away pid namespace on a pty) | 17/17 (includes mandatory-mount failure and DHCP-flag tests) |
| Same suites against the ORIGINAL 1.1 source | **failed**: 9/27 unit and 5/13 PID-1 checks; race test failed at trial 0 — the bugs fixed in 1.2 |
| `bare/wlib.h` logic under ASan/UBSan | 64/64 |
| Bare kernel cross-compile (clang, aarch64-none-elf, `-Werror`) | builds, no undefined symbols |

Technique caveat: host tests compile the real source against shims; they prove logic and signal handling, not behaviour on a real kernel. The 1.2 fixes `admin=0`, Ctrl-C, the shutdown-signal race and invalid `dns=` are **not** asserted by any in-guest test yet (the selftest does not cover them).

## 1.3-dev (milestone 1)
| Check | Result (sandbox, 2026-12-24) |
|---|---|
| `sh tests/host-tests.sh` | 41 steps, 0 failed, 0 skipped (also in CI) |
| `tests/host/test_tools.sh` (secaudit good fixture + 28 mutated fixtures, sysinfo, privacy, help, xmas, theme) | 63/63; deliberately breaking the setuid check made it FAIL (checked) |
| New unit tests for the fixed bugs against the ORIGINAL sources | failed before the fixes (run.sh 3 cases, wrathinit 2, bare 1), pass after |
| In-guest (QEMU, GitHub Actions run `51605652727`, commit `c388b95`) | host 41/41; selftest 47/47; `secaudit` pass=61 warn=2 fail=0; `theme-test` 8 checks per theme PASS; admin-test, net-test, bare-test PASS; resolved kernel config passes all new REQUIRE checks. Not run on hardware. |

## WrathAI
See `docs/wrathai/WRATHAI_TESTING.md` (42 unit tests; real-inference integration test, 15/15 on CI run `48964156738`).

## Written, NOT executed anywhere
| Test | Why not run |
|---|---|
| `run.bat` (Windows launcher) | no Windows |
| Any test on Termux / ARM hardware | no device available to the author of 1.2 |

## Not started
Android emulator/Cuttlefish and CTS/VTS (need an AOSP build on a large x86-64 host, see ARCHITECTURE.md); physical-device tests (no supported device; never automated); hardware tests (display, touch, camera, audio, battery, Wi-Fi, Bluetooth, cellular, sensors); performance/battery/thermal benchmarks (no boot-time or speed numbers exist); app, permission, update and recovery tests (the components do not exist); in-guest tests for the 1.2 hardening.

## Running it
`tools/wrath test all` = kconfig + initramfs + host + boot + net + bare; tests that need QEMU are reported **SKIPPED** (never passed) when `qemu-system-aarch64` is missing, and `tools/wrath test all --strict` turns skips into a failure. On Termux: `tools/wrath doctor` first; QEMU there is software emulation and slow (`WRATH_TIMEOUT_SCALE=4`).
