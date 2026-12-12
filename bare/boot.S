/* SPDX-License-Identifier: GPL-2.0-or-later */
.section .text.boot
.global _start
_start:
    mrs x0, mpidr_el1
    and x0, x0, #0xffffff        // Aff2:Aff1:Aff0 - only core 0.0.0 boots, the rest park (was: Aff0 & 3)
    cbnz x0, park
    mov x0, #(3 << 20)
    msr cpacr_el1, x0
    adr x0, vectors              // exceptions land in exc_common instead of hanging the CPU
    msr vbar_el1, x0
    isb
    ldr x0, =__stack_top
    mov sp, x0
    ldr x0, =__bss_start
    ldr x1, =__bss_end
1:  cmp x0, x1
    b.hs 2f
    str xzr, [x0], #8
    b 1b
2:  bl kmain
park:
    wfe
    b park

// Common exception path: fresh stack, report ESR/FAR/ELR from C, never returns.
exc_common:
    mrs x0, esr_el1
    mrs x1, far_el1
    mrs x2, elr_el1
    ldr x3, =__stack_top
    mov sp, x3
    bl exception_report
    b park

// VBAR_EL1 needs 2 KiB alignment; 16 entries of 128 bytes (4 types x 4 exception levels/states).
.section .text.vectors, "ax"
.balign 0x800
.global vectors
vectors:
.rept 16
    .balign 0x80
    b exc_common
.endr
