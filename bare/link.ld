/* SPDX-License-Identifier: GPL-2.0-or-later */
ENTRY(_start)
PHDRS {
  text PT_LOAD FLAGS(5);
  rodata PT_LOAD FLAGS(4);
  data PT_LOAD FLAGS(6);
}
SECTIONS {
  /* Anything the toolchain adds on its own (build-id/property notes, unwind tables, comments) is dropped:
     as orphan sections these were placed at the load address and overlapped .text. */
  /DISCARD/ : { *(.note*) *(.eh_frame*) *(.comment) *(.interp) }
  . = 0x40080000;
  .text : { *(.text.boot) *(.text*) } :text
  . = ALIGN(4096);
  .rodata : { *(.rodata*) *(.srodata*) } :rodata
  . = ALIGN(4096);
  .data : { *(.data*) *(.sdata*) *(.got*) } :data
  . = ALIGN(16);
  __bss_start = .;
  .bss : { *(.bss*) *(.sbss*) *(COMMON) } :data
  . = ALIGN(16);
  __bss_end = .;
  . = ALIGN(4096);
  __heap_start = .;
  . += 0x100000;
  . += 0x10000;
  __stack_top = .;
}
