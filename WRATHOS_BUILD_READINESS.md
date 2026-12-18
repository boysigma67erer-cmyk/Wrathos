# WrathOS Obsidian: build readiness

Last updated: 2026-12-17, repository commit `d32cd57` plus the documentation changes that accompany this file.
Every result below was read from a GitHub Actions log (run IDs given) or from a local command whose output is
quoted. Anything not run is listed under "Not verified". Nothing here has been run on a phone or any physical
hardware.

## 1. Verdict

| Question | Answer |
|---|---|
| Can the repository produce a real, reproducible build? | **Yes, for the QEMU Linux lab.** It rebuilds from pinned source tarballs, boots, and two runners produced byte-identical outputs (run `49063745206`). |
| Can it build an Android emulator image, a GSI, or a device-specific Android image? | **No.** The repository contains no Android platform tree. See section 3. |
| Is anything here an Android operating system today? | **No.** The Obsidian mission (an Android-compatible OS) has not started at the build level. Only planning documents, a device registry and CI discipline exist for it. |

## 2. Repository architecture and build system

Foundation actually present (92 tracked files at the time of the check):

| Component | Path | What it is | Build system |
|---|---|---|---|
| Linux kernel config | `kernel.config` | Hardened config for Linux 6.6, arm64, QEMU `virt` | Linux kbuild (`make olddefconfig && make Image`) |
| PID 1 | `src/wrathinit.c` | Custom init, 1 C file | `aarch64-linux-gnu-gcc`, static, hardened flags |
| Userland | `overlay/`, BusyBox 1.36.1 | Static BusyBox plus config files and scripts | BusyBox `make defconfig` + static |
| Initramfs | `build.sh`, `tools/initramfs.py` | newc cpio, gzip; normalized for reproducibility | `build.sh` |
| Bare-metal kernel | `bare/` | Independent small AArch64 kernel (lab) | `make -C bare` (gcc or clang) |
| Launcher | `run.sh`, `run.bat` | QEMU launchers | none |
| WrathAI | `wrathai/` | Local assistant, Python standard library, drives llama.cpp | Python; llama.cpp built by CI with cmake |
| Device registry | `devices/`, `tools/devices.py` | Evidence-gated device records and generated matrix | Python |
| Tests | `tests/` | Host, in-guest (QEMU), WrathAI, static analysis | shell and Python |
| CI | `.github/workflows/` | `ci.yml`, `wrathai.yml`, `release.yml`, `platform-probe.yml` | GitHub Actions |

The operating-system foundation is **Linux 6.6 + BusyBox + a custom init**, not Android. Sources are official
tarballs pinned by SHA-256 in `sources.sha256`; a mismatch fails the build.

## 3. Supported build targets

| Target | Buildable now? | Evidence / reason |
|---|---|---|
| QEMU arm64 Linux image (`Image` + `initramfs.cpio.gz`) | **Yes** | Built from source in CI, run `49063745206` (job `build`) |
| `bare/wrath-core.elf` | **Yes** | Rebuilt with `make -C bare clean all` in CI and booted: BARE-TEST 14 checks |
| llama.cpp + WrathAI inference | **Yes (Linux, x86-64 and ARM64)** | Run `49063745259`: built at the pinned commit; 17 integration checks on both runners |
| Android emulator image (Cuttlefish / goldfish) | **No** | No AOSP manifest, product makefile or device config in the repository; no AOSP source has been fetched |
| Generic System Image (GSI) | **No** | Same. Google publishes GSIs, but a Google GSI is not a WrathOS build |
| Device-specific Android image | **No** | No device tree, kernel source pointer or vendor blob list; the only device records are `candidate` and `researched` |

Search used to confirm the missing Android files:
`git ls-files | grep -iE "(^|/)(Android\.bp|Android\.mk|AndroidProducts\.mk|BoardConfig.*\.mk|device\.mk|default\.xml|manifest.*\.xml|vendor/|proprietary-files\.txt|\.repo/)"`
returned nothing.

These three Android targets are not interchangeable: an emulator image is built for a virtual device, a GSI is a
generic system partition that needs a compatible vendor partition, and a device image needs that device's kernel
and vendor blobs. Details in `docs/platform/FEASIBILITY.md`.

## 4. Dependencies and resources

| Item | Needed for | Measured |
|---|---|---|
| `gcc gcc-aarch64-linux-gnu make flex bison bc libssl-dev libelf-dev cpio curl python3 xz-utils bzip2` | QEMU lab build (`build.sh` installs them via apt unless `SKIP_APT=1`) | Install list from `build.sh` |
| `qemu-system-arm` | Boot, net and bare tests | Used in CI |
| `clang lld llvm` | Static analysis and host tests | Used in CI |
| GitHub free runner, x86-64 | Everything above | 4 vCPU, ~15.9 GB RAM, ~85 GB free disk, `/dev/kvm` present (probe run `49063745208`) |
| GitHub free runner, ARM64 | WrathAI on ARM64 | 4 cores, ~15.9 GB RAM, ~106 GB free disk, **no** `/dev/kvm` |
| Full AOSP build | Any Android image | x86-64, at least 400 GB disk, at least 64 GB RAM ([source.android.com](https://source.android.com/docs/setup/requirements)). **The free runner has neither.** |

The sandbox this report was written in has no QEMU, no AArch64 gcc and no package installs; all builds and boots
therefore ran on GitHub Actions.

## 5. Build commands

Exact commands (all run in CI; the host commands also ran locally):

```
./build.sh                          # fetch pinned sources, build BusyBox, kernel, wrathinit, initramfs
make -C bare clean all              # bare-metal kernel (clean first: a checkout resets mtimes)
sudo sh tests/host-tests.sh         # 32 host steps incl. PID-1 suite (needs root + unshare)
bash tests/boot-test.sh             # boot under QEMU + in-guest selftest (39 checks)
bash tests/admin-test.sh            # 7 boots: who gets a root shell
bash tests/net-test.sh              # DHCP address, route, DNS, renewal (8 checks)
bash tests/bare-test.sh             # bare kernel boot + fault recovery (14 checks)
python3 -B tools/devices.py check   # device registry evidence gate + generated matrix
python3 -B -m unittest discover -s tests/wrathai -p 'test_*.py'    # 45 WrathAI unit tests
```

Reproducibility check (CI): `./build.sh`, copy outputs, `CLEAN=1 SKIP_APT=1 ./build.sh`, compare hashes; then
job `cross-job-reproducibility` compares the `build` and `reproducible` jobs.

## 6. Results and evidence

CI run `49063745206` (workflow `build-and-test`, commit `d32cd57`), all jobs success:

| Job | Result read from the log |
|---|---|
| `host` | `== 32 passed, 0 failed, 0 skipped ==` (includes clang static analyzer on `src/wrathinit.c` and the bare unit tests, the PID-1 suite with 17 tests, kernel-config checks, initramfs lint and the new normalizer tests, device registry gate) |
| `build` | `initramfs check: 428 entries, 0 FAIL, 0 WARN`; `SELFTEST DONE pass=39 fail=0`; `ADMIN-TEST PASS (7 boots)`; `NET-TEST PASS (8 checks)`; `BARE-TEST PASS (14 checks)` |
| `reproducible` | Two clean builds on one runner: identical `Image` and `initramfs.cpio.gz` |
| `cross-job-reproducibility` | The `build` and `reproducible` jobs, on different runners, produced identical outputs (hashes in section 7) |
| `source-hashes` | Pins in `sources.sha256` checked against upstream hosts (success) |

CI run `49063745259` (workflow `wrathai`, same commit): `unit` 45 tests OK; `inference` on `ubuntu-24.04` and
`ubuntu-24.04-arm`: real Qwen3-1.7B model, 17 checks passed, 0 failed, including "a request WITHOUT the session
key is rejected by the real server [HTTP 401]". ARM64 decode about 18 tokens/s on the runner (a CI runner is not a phone).

CI run `49063745208` (workflow `platform-probe`): see `docs/platform/FEASIBILITY.md` section 5 and `docs/STATUS.md`.
The AOSP manifest is reachable and `repo init` of `android-16.0.0_r1` works; re-run `50118828393` counts 987 git projects in that manifest (24 MB of metadata). Neither is a build: no source was synced.

## 7. Artifacts and verification

| Artifact | SHA-256 (CI-built, run `49063745206`) | Verification |
|---|---|---|
| `Image` | `22b18c7506073e57b6a8a4808f187abc4ca35b74ad62f9529b97d8743118edb9` | Identical in the `build` job, both `reproducible` builds, and across runners; booted in QEMU |
| `initramfs.cpio.gz` | `9351d20d47d5e5f32770d4c1138938ed3f73f0ca39b312f0488818df751dfcc8` | Same; `tools/initramfs.py check` 0 FAIL; booted in QEMU |
| `bare/wrath-core.elf` (CI rebuild) | not recorded | `tools/elfcheck.py` and QEMU boot (14 checks); hash was not captured |
| `work/SOURCES.sha256`, `TOOLCHAIN.txt`, `OUTPUTS.sha256`, `kernel.resolved.config` | uploaded as artifact `wrathos-build` | Not downloaded here (the sandbox cannot reach artifact storage); tool versions are therefore **not recorded in this report** |

The `Image`, `initramfs.cpio.gz` and `init` binary **committed to the repository are older builds** and do not
match the CI outputs above. Replacing them needs a decision from the owner on how CI may publish binaries (an earlier
attempt to push binaries from CI was blocked by a safety check and was not retried).

## 8. What was fixed during this mission

| Problem | Evidence | Fix |
|---|---|---|
| `initramfs.cpio.gz` differed between CI jobs for the same commit (`4f824c5f…` vs `42731780…`, run `49042664719`) | Hashes in that run's logs | `tools/initramfs.py normalize` renumbers the inode and device numbers GNU cpio copies from the packing filesystem; 8 unit tests, mutation-checked; wired into `build.sh`. Verified by run `49063745206` |
| The reproducibility check could not see that class of bug (one runner, same filesystem state) | Same | New CI job `cross-job-reproducibility` compares the `build` and `reproducible` jobs |
| Earlier docs claimed "bit-identical" too broadly | Same | Claims corrected, then upgraded only after the cross-runner run passed |
| Probe printed 0 manifest projects | Probe log | `repo list` hides unsynced projects; changed to `repo list -a` (not yet re-run) |

## 9. Known blockers

1. **No Android platform in the repository.** No AOSP manifest, product definition, device tree or vendor list.
2. **No build host for AOSP.** The free runner has about 16 GB RAM; AOSP asks for 64 GB RAM and 400 GB disk.
3. **No device chosen.** Both device records have unverified facts; the realme Note 60x record has none.
4. **Committed binaries are stale** (section 7); publishing CI binaries needs an explicit owner decision.
5. **Upstream PGP signatures of the kernel and BusyBox tarballs are not verified** (hash pins only).
6. **No signing infrastructure.** No release keys exist; none may be committed.
7. **Owner decisions pending:** copyright-holder wording in `NOTICE.md`, confirmation of the AOSP-first direction,
   GitHub private vulnerability reporting.
8. **Legal review needed** before redistributing any vendor blob, and before using the word "compatible".

## 10. Next steps toward emulator and physical-device testing

1. Estimate the source download size: 987 projects are listed in the Android 16 manifest, and none has been synced yet.
2. On the x86-64 runner (`/dev/kvm` present), test whether a **prebuilt** Cuttlefish/emulator image boots. This
   tests the harness, not WrathOS. Only then decide how to build a WrathOS emulator image.
3. Owner names one non-primary test device. Record its facts in `devices/` from public sources (status `researched`).
4. With explicit owner approval and a recovery path, the owner boots a prebuilt GSI on that device (status
   `gsi-booted` only with a dated report and image hash). WrathOS tooling never unlocks, flashes or wipes a device.
5. Rent or self-host an AOSP build machine; build a minimal product with no WrathOS changes first and check
   reproducibility before adding anything.
6. Add WrathOS-specific work (system apps, Advanced Mode, privacy defaults) only on top of a build that boots.

## 11. Not verified

- Anything on a phone, in Termux, or on any physical device.
- `tests/net-test.sh`, `bare-test.sh` etc. have run only on GitHub x86-64 runners under QEMU software emulation.
- `run.bat` and `.github/workflows/release.yml` have never run.
- Reproducibility across build paths, toolchain versions and distributions.
- Upstream PGP signatures; the security of the kernel configuration beyond the checks listed.
- WrathAI answer quality; WrathAI on Android.
- Everything in the Obsidian directive that concerns Android: AVB, SELinux policy, Advanced Mode, OTA, device
  support. No part is implemented in an Android build.
