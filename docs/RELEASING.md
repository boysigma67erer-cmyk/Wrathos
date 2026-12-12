# Release process

Status: the process is defined and automated in `.github/workflows/release.yml`, but **no release has been made and the
workflow has never run** (it is validated only as YAML). Releasing is done by the project owner by pushing a tag.

## Versioning
`MAJOR.MINOR.PATCH` with a pre-release suffix:
| Kind | Tag | Meaning |
|---|---|---|
| Development build | none (every CI run) | Workflow artifact `wrathos-build`; no promises. |
| Experimental release | `v1.3.0-exp.1` | Builds and passes all CI tests; known to be incomplete; published as a GitHub *pre-release*. |
| Release candidate | `v1.3.0-rc.1` | Feature complete for the stated scope, only fixes follow. Also a pre-release. |
| Stable | `v1.3.0` | **Not allowed yet.** The workflow refuses such tags. |

## Stable criteria (all required; none is met today)
1. At least one **physical device** is listed as supported in `docs/DEVICE_COMPATIBILITY.md` with a dated, reproducible test report. QEMU is not a device.
2. Verified boot / signed updates with rollback and a tested recovery path exist, and the upgrade/recovery documentation has been followed end to end.
3. No open P0/P1 issue in `docs/KNOWN_ISSUES.md`; all CI jobs green on the release commit, including `reproducible`.
4. Artifacts are checksummed **and signed**, and the verification instructions have been tested.
5. A security review of the permission/storage model has been done and published.

## What the workflow does on a tag push
Host tests -> build from the pinned sources -> kconfig/initramfs checks -> boot, `admin` boot-argument, networking and
bare-kernel tests **on the exact files being released** -> `SHA256SUMS` -> GitHub pre-release with: `Image`,
`initramfs.cpio.gz`, `bare/wrath-core.elf`, `sources.sha256`, resolved kernel config, toolchain versions, `LICENSE`,
`NOTICE.md`, `KNOWN_ISSUES.md`, and the unmodified upstream Linux and BusyBox tarballs (GPL corresponding source).
A manual run of the workflow is a dry run: same steps, uploaded as a workflow artifact, no release.

## Not implemented yet
- **Signing.** Checksums protect against corruption, not against a tampered release page. Candidate: GitHub artifact attestations or a project signing key; to be added and *tested* before any stable release.
- Release notes are GitHub-generated from commits plus a fixed experimental warning; there is no curated changelog automation.
- Upgrade and recovery documentation: there is nothing to upgrade or recover yet (RAM-only system).
