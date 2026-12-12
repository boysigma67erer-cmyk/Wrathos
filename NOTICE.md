# Licensing and third-party notices

## WrathOS original code
`SPDX-License-Identifier: GPL-2.0-or-later` — the full GPL v2 text is in [LICENSE](LICENSE).
Covers: `src/` (wrathinit), `bare/` (experimental kernel), `tools/`, `tests/`, `build.sh`, `run.sh`, `run.bat`, `overlay/` (boot scripts), `kernel.config` and the documentation.
Chosen because it matches the licenses of the Linux kernel and BusyBox that WrathOS ships with, while "or later" keeps the option of GPLv3 (needed to combine with Apache-2.0 code such as parts of AOSP). Changing it is a one-line decision for the project owner.
**Copyright holder: "The WrathOS authors" is a placeholder; the owner must confirm who holds the copyright** (and consider that part of the code was written with AI assistance) before the first official release.

## Bundled third-party software (inside `Image` and `initramfs.cpio.gz`)
| Component | Version | License | Upstream |
|---|---|---|---|
| Linux kernel | 6.6 (built from the unmodified kernel.org release; only configuration: `kernel.config`) | GPL-2.0-only with the Linux-syscall-note | https://www.kernel.org |
| BusyBox | 1.36.1 (unmodified; static build; configuration: `defconfig` + `CONFIG_STATIC=y`, `CONFIG_TC` off) | GPL-2.0-only | https://busybox.net |
| `/bin/busybox` links its C library statically (see `build.sh` for the toolchain) | the cross-toolchain's libc and its license apply to the static binary | see toolchain | |

**Corresponding source.** WrathOS applies **no source patches** to Linux or BusyBox. The corresponding source of any binary built from this repository is: the unmodified upstream release listed above (URLs and SHA-256 in `sources.sha256` once pinned), plus `kernel.config`, `overlay/`, `src/` and `build.sh` from the matching commit. If you received a WrathOS binary and cannot get the source this way, open an issue and it will be provided. (This is a statement of intent by the project, not legal advice; hosting copies of the upstream tarballs next to each release is planned.)

## Not bundled
No Google Play Services, no proprietary firmware, no proprietary apps. QEMU, GCC, LLVM, Python and the GitHub Actions images are build/test tools and are not distributed.
