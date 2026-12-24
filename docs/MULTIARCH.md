# Multi-architecture strategy (research; nothing here except AArch64 has been built or booted)

**AArch64 is the only verified target**: CI rebuilds it from source and boots it in QEMU (`virt`, Cortex-A72). Everything below is a plan with the work it would take. No other architecture is claimed to work.

| Target | Why | What is architecture-specific | What is already portable | Work to try it | Status |
|---|---|---|---|---|---|
| AArch64 | primary; phones | `kernel.config` (PTR_AUTH, BTI, MTE gap, KPTI), `run.sh` (`qemu-system-aarch64 -M virt`), `bare/` (AArch64 assembly) | `wrathinit` (portable C, static), BusyBox, overlay scripts, tests | none | **CI-verified** |
| x86_64 | the CI x86 runner has `/dev/kvm` (measured by the platform probe): fast boot tests; most PCs | kernel config (`console=ttyS0`, no PTR_AUTH/BTI), QEMU `-M q35`, SMEP/SMAP/CET options | wrathinit, BusyBox (native build), overlay | an x86_64 kernel config, `ARCH=` handling in `build.sh`, an `x86` CI job | UNTESTED, not started |
| RISC-V 64 | open ISA; QEMU `virt` supports it | kernel config, `qemu-system-riscv64`, cross toolchain `riscv64-linux-gnu-gcc` | wrathinit, BusyBox, overlay | cross-build job in CI | UNTESTED, not started |
| ARMv7 (32-bit) | old phones/boards | kernel config, `-cpu cortex-a15`, `arm-linux-gnueabihf-gcc`; 32-bit `time_t` and address space limits | wrathinit (must be rechecked for 32-bit types: `-Wconversion` is already on) | cross-build job; fix any 32-bit assumptions | UNTESTED, not started |

Method when it is time: one architecture at a time; split `kernel.config` into a common fragment plus a per-arch fragment so a hardening option is written once; add a REQUIRE list per arch to `tests/kconfig-check.sh`; keep the same in-guest `selftest`/`secaudit` as the pass criterion; never mark an architecture supported until CI boots it and runs the selftest. `bare/` stays AArch64-only (it is an assembly-level teaching kernel). KVM on the x86 runner would not help the AArch64 guest (different architecture: still software emulation).
