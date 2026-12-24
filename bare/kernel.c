/* SPDX-License-Identifier: GPL-2.0-or-later */
/* wrath-core: tiny bare-metal AArch64 kernel (QEMU virt, PL011 UART, no MMU). A learning/diagnostic
 * core, NOT part of the Linux path. All hardware-free logic lives in wlib.h (unit-tested on the host). */
#include "wlib.h"
#define UART ((volatile u32*)0x09000000UL)
extern char __heap_start[], __bss_start[];

static void putc(char c){ if(c=='\n') putc('\r'); while(UART[6]&(1<<5)){} UART[0]=(u32)c; }
static int getc(void){ while(UART[6]&(1<<4)){} return (int)(UART[0]&0xff); }
static void puts(const char*s){ while(*s) putc(*s++); }
static void puthex(u64 v,int digits){ char b[17]; w_hex(b,v,digits); puts(b); }
static void putdec(u64 v){ char b[21]; puts(w_utoa(v,b)); }
static void putsdec(long v){ char b[22]; puts(w_stoa(v,b)); }

/* ---- timer ---- */
static u64 ticks(void){ u64 v; asm volatile("mrs %0, cntpct_el0":"=r"(v)); return v; }
static u64 freq(void){ u64 v; asm volatile("mrs %0, cntfrq_el0":"=r"(v)); return v ? v : 1; }
static void sleep_ms(u64 ms){ u64 e=ticks()+freq()*ms/1000; while(ticks()<e){} }

/* ---- bump allocator (never frees; rewriting a file reuses its buffer, see wfs_write) ---- */
static u64 heap_ptr, heap_end;
static void* kalloc(u64 n){ n=(n+15)&~15UL; if(heap_ptr+n>heap_end) return 0; void*p=(void*)heap_ptr; heap_ptr+=n; return p; }
static struct w_fs fs;

static int readline_(char*buf,int max){ int n=0; for(;;){ int c=getc();
  if(c=='\r'||c=='\n'){ putc('\n'); buf[n]=0; return n; }
  if((c==127||c==8)&&n>0){ n--; puts("\b \b"); continue; }
  if(c>=32&&c<127&&n<max-1){ buf[n++]=(char)c; putc((char)c);} } }
static void psci(u32 fn){ register u64 x0 asm("x0")=fn; asm volatile("hvc #0"::"r"(x0)); }

static void cmd_help(void){ puts("help clear echo <txt>   uptime   mem   peek <addr>   hexdump <addr> [n<=4096]\n"
  "ls   write <file> <text>   cat <file>   rm <file>   sleep <ms<=600000>   calc <a> <+-*/%> <b>\n"
  "banner   fault   reboot   poweroff        numbers: decimal, 0xHEX, -negative (calc only)\n"); }

static void usage(const char*u){ puts("usage: "); puts(u); putc('\n'); }

__attribute__((noreturn)) static void shell(void){
  char line[128]; char*av[64];   /* 127 chars hold at most 64 words: nothing is ever dropped */
  for(;;){
    puts("\x1b[1;32mwrath\x1b[0m> "); readline_(line,sizeof line);
    int ac=w_split(line,av,64); if(!ac) continue; const char*c=av[0];
    if(!w_strcmp(c,"help")) cmd_help();
    else if(!w_strcmp(c,"clear")) puts("\x1b[2J\x1b[H");
    else if(!w_strcmp(c,"echo")){ for(int i=1;i<ac;i++){ puts(av[i]); putc(' ');} putc('\n'); }
    else if(!w_strcmp(c,"uptime")){ char b[32]; w_fmt_uptime(b,ticks()*1000/freq()); puts(b); putc('\n'); }
    else if(!w_strcmp(c,"mem")){ puts("heap used: "); putdec(heap_ptr-(u64)__heap_start); puts(" / "); putdec(heap_end-(u64)__heap_start); puts(" bytes\n"); }
    else if(!w_strcmp(c,"peek")){ u64 a;
      if(ac<2){ usage("peek <addr>"); continue; }
      if(w_parse_u64(av[1],&a)){ puts("bad address\n"); continue; }
      /* MMU is off, so memory is device memory and an unaligned access faults */
      if(a&7){ puts("peek needs an 8-byte aligned address\n"); continue; }
      puts("0x"); puthex(*(volatile u64*)a,16); putc('\n'); }
    else if(!w_strcmp(c,"hexdump")){ u64 a,n=64;
      if(ac<2){ usage("hexdump <addr> [n]"); continue; }
      if(w_parse_u64(av[1],&a)||(ac>2&&w_parse_u64(av[2],&n))){ puts("bad number\n"); continue; }
      if(n>4096){ puts("n capped at 4096\n"); n=4096; }
      for(u64 i=0;i<n;i+=16){ puthex(a+i,8); puts(": "); for(u64 j=0;j<16&&i+j<n;j++){ puthex(*(volatile u8*)(a+i+j),2); putc(' ');} putc('\n'); } }
    else if(!w_strcmp(c,"ls")){ for(int i=0;i<W_MAXF;i++) if(fs.f[i].used){ puts(fs.f[i].name); puts("  "); putdec(fs.f[i].size); puts(" B\n"); } }
    else if(!w_strcmp(c,"write")){
      if(ac<3){ usage("write <file> <text>"); continue; }
      char t[128]; int k=0; for(int i=2;i<ac;i++){ for(char*p=av[i];*p&&k<127;p++) t[k++]=*p; if(i<ac-1&&k<127) t[k++]=' '; } t[k]=0;
      int r=wfs_write(&fs,kalloc,av[1],t);
      if(r==-3) puts("bad file name (1..23 characters)\n"); else if(r==-1) puts("no free file slots\n"); else if(r) puts("out of memory\n"); }
    else if(!w_strcmp(c,"cat")){ if(ac<2){ usage("cat <file>"); continue; }
      struct w_file*f=wfs_find(&fs,av[1]); if(f&&f->data){ puts(f->data); putc('\n'); } else puts("no such file\n"); }
    else if(!w_strcmp(c,"rm")){ if(ac<2){ usage("rm <file>"); continue; } if(wfs_rm(&fs,av[1])) puts("no such file\n"); }
    else if(!w_strcmp(c,"sleep")){ u64 ms; if(ac<2){ usage("sleep <ms>"); continue; }
      if(w_parse_u64(av[1],&ms)){ puts("bad number\n"); continue; }
      if(ms>600000){ puts("sleep capped at 600000 ms\n"); ms=600000; } sleep_ms(ms); }
    else if(!w_strcmp(c,"calc")){ long a,b,r;
      if(ac<4){ usage("calc <a> <+-*/%> <b>"); continue; }
      if(w_parse_s64(av[1],&a)||w_parse_s64(av[3],&b)){ puts("bad number\n"); continue; }
      int e=w_calc(a,av[2][0],b,&r);
      if(av[2][1]||e==-1) puts("bad op (use + - * / %)\n"); else if(e==-2) puts("division by zero\n"); else if(e==-3) puts("overflow\n");
      else { putsdec(r); putc('\n'); } }
    else if(!w_strcmp(c,"banner")) puts(" __        ______      _  _____ _   _\n \\ \\      / /  _ \\    / \\|_   _| | | |\n  \\ \\ /\\ / /| |_) |  / _ \\ | | | |_| |\n   \\ V  V / |  _ <  / ___ \\| | |  _  |\n    \\_/\\_/  |_| \\_\\/_/   \\_\\_| |_| |_|\n");
    else if(!w_strcmp(c,"fault")){ puts("raising a CPU exception (brk #0) to exercise the handler...\n"); asm volatile("brk #0"); }
    else if(!w_strcmp(c,"reboot")) psci(0x84000009);
    else if(!w_strcmp(c,"poweroff")) psci(0x84000008);
    else puts("unknown command (try 'help')\n");
  }
}

/* Called from the vector table (boot.S) on ANY exception, on a fresh stack. Without vectors a bad
 * access (e.g. `peek` of an unmapped address) sends the CPU into the weeds and the system hangs
 * silently. Here: report it and drop back to the prompt; RAM files survive. */
__attribute__((noreturn)) void exception_report(u64 esr,u64 far,u64 elr){
  puts("\n\x1b[1;31m[fault]\x1b[0m ESR=0x"); puthex(esr,8); puts(" (EC=0x"); puthex(esr>>26,2);
  puts(") FAR=0x"); puthex(far,16); puts(" ELR=0x"); puthex(elr,16); puts("\nrecovered; back at the prompt\n");
  shell();
}

void kmain(void){
  heap_ptr=(u64)__heap_start; heap_end=heap_ptr+0x100000;
  wfs_write(&fs,kalloc,"readme.txt","Welcome to WrathOS - written from scratch for AArch64.");
  puts("\x1b[2J\x1b[H\x1b[1;36mWrathOS 0.2\x1b[0m (AArch64, from scratch)\nType 'help'.\n\n");
  shell();
}
