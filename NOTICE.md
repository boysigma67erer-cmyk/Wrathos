# Licensing and third-party notices

## WrathOS original code
`SPDX-License-Identifier: GPL-2.0-or-later` — the full GPL v2 text is in [LICENSE](LICENSE).
Covers: `src/` (wrathinit), `bare/` (experimental kernel), `tools/`, `tests/`, `build.sh`, `run.sh`, `run.bat`, `overlay/` (boot scripts), `kernel.config` and the documentation.
Chosen because it matches the licenses of the Linux kernel and BusyBox that WrathOS ships with, while "or later" keeps the option of GPLv3 (needed to combine with Apache-2.0 code such as parts of AOSP). Changing it is a one-line decision for the project owner.
**Copyright holder: "The WrathOS authors" is the chosen collective wording (`docs/DECISIONS.md`); the owner may replace it with a name, and should confirm the legal position** (part of the code was written with AI assistance) before the first official release.

## Bundled third-party software (inside `Image` and `initramfs.cpio.gz`)
| Component | Version | License | Upstream |
|---|---|---|---|
| Linux kernel | 6.6 (built from the unmodified kernel.org release; only configuration: `kernel.config`) | GPL-2.0-only with the Linux-syscall-note | https://www.kernel.org |
| BusyBox | 1.36.1 (unmodified; static build; configuration: `defconfig` + `CONFIG_STATIC=y`, `CONFIG_TC` off) | GPL-2.0-only | https://busybox.net |
| `/bin/busybox` links its C library statically (see `build.sh` for the toolchain) | the cross-toolchain's libc and its license apply to the static binary | see toolchain | |

**Corresponding source.** WrathOS applies **no source patches** to Linux or BusyBox. The corresponding source of any binary built from this repository is: the unmodified upstream release listed above (official tarball names and SHA-256 in `sources.sha256`; URLs in `build.sh`), plus `kernel.config`, `overlay/`, `src/` and `build.sh` from the matching commit. If you received a WrathOS binary and cannot get the source this way, open an issue and it will be provided. (This is a statement of intent by the project, not legal advice; hosting copies of the upstream tarballs next to each release is planned.)

## WrathAI (`wrathai/`)
WrathAI's own code is GPL-2.0-or-later like the rest. It does **not** include or redistribute any third-party code or model: the llama.cpp runtime (MIT, pinned commit in `.github/workflows/wrathai.yml`) is built by the user/CI, and the model file (Qwen3-1.7B GGUF, Apache-2.0 per its model cards) is downloaded on the user's explicit request after a SHA-256 check. Their licenses apply to those downloads; see `docs/wrathai/WRATHAI_MODELS.md`.

## Not bundled
No Google Play Services, no proprietary firmware, no proprietary apps. QEMU, GCC, LLVM, Python and the GitHub Actions images are build/test tools and are not distributed.
