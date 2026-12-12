# SPDX-License-Identifier: GPL-2.0-or-later
# Build wrath-core.   make                     (Debian/Ubuntu: apt install gcc-aarch64-linux-gnu)
#                     make TOOLCHAIN=clang   (Termux: pkg install clang lld; also macOS/LLVM)
#                     make test              (host unit tests for wlib.h; needs a host C compiler)
TOOLCHAIN ?= gcc
ifeq ($(TOOLCHAIN),clang)
CC      = clang --target=aarch64-none-elf
LDFLAGS = -fuse-ld=lld
PIE     =
OBJCOPY = llvm-objcopy
else
CC      = aarch64-linux-gnu-gcc
# GCC may turn a copy loop into a call to memcpy(): there is no libc here, so forbid the transformation.
EXTRA   = -fno-tree-loop-distribute-patterns
PIE     = -no-pie
OBJCOPY = aarch64-linux-gnu-objcopy
endif
CF = -O2 -ffreestanding -nostdlib -mgeneral-regs-only -fno-builtin -fno-stack-protector -fno-pic -mno-outline-atomics -fno-asynchronous-unwind-tables -fno-unwind-tables -Wall -Wextra $(EXTRA)
all: wrath-core.elf wrath-core.bin
# --build-id=none: the linker's default build-id note became an orphan section at the load address and
# overlapped .text once link.ld got separate segments (QEMU: "ROM regions are overlapping"). tools/elfcheck.py guards this.
wrath-core.elf: boot.S kernel.c wlib.h link.ld
	$(CC) $(CF) -T link.ld boot.S kernel.c -o $@ -static $(PIE) $(LDFLAGS) -Wl,--build-id=none
	@if command -v python3 >/dev/null 2>&1; then python3 -B ../tools/elfcheck.py $@ >/dev/null || { python3 -B ../tools/elfcheck.py $@; exit 1; }; else echo "note: python3 missing, skipping tools/elfcheck.py"; fi
wrath-core.bin: wrath-core.elf
	$(OBJCOPY) -O binary $< $@
run: wrath-core.elf
	qemu-system-aarch64 -M virt -cpu cortex-a72 -m 256 -nographic -kernel wrath-core.elf
test:
	t=$$(mktemp -d) && cc -O1 -g -Wall -Wextra -Wshadow -Wconversion -o $$t/unit_bare ../tests/host/unit_bare.c && $$t/unit_bare; rc=$$?; rm -rf $$t; exit $$rc
clean:
	rm -f wrath-core.elf wrath-core.bin
.PHONY: all run test clean
