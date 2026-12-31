/* SPDX-License-Identifier: GPL-2.0-or-later */
/* wlib.h - freestanding, hardware-free logic for wrath-core (the bare-metal AArch64 kernel).
 *
 * Included by kernel.c on the target AND by tests/host/unit_bare.c on the host, so it must not
 * touch hardware, libc, or global state: everything is passed in. */
#ifndef WLIB_H
#define WLIB_H
typedef unsigned long u64; typedef unsigned int u32; typedef unsigned char u8;

#define W_LONG_MIN (-9223372036854775807L - 1)

static int w_strcmp(const char *a, const char *b) { while (*a && *a == *b) { a++; b++; } return *(const u8 *)a - *(const u8 *)b; }
static u64 w_strlen(const char *s) { u64 n = 0; while (s[n]) n++; return n; }
static void w_memcpy(void *d, const void *s, u64 n) { u8 *a = d; const u8 *b = s; while (n--) *a++ = *b++; }

/* ---- number parsing --------------------------------------------------------------------- */
/* Accepts decimal or 0x-hex, no sign. 0 = ok, -1 = syntax error (empty, junk, "0x" alone), -2 = overflow. */
static int w_parse_u64(const char *s, u64 *out) {
  u64 v = 0, base = 10; int digits = 0;
  if (s[0] == '0' && (s[1] == 'x' || s[1] == 'X')) { base = 16; s += 2; }
  for (; *s; s++) {
    u64 d;
    if (*s >= '0' && *s <= '9') d = (u64)(*s - '0');
    else if (base == 16 && *s >= 'a' && *s <= 'f') d = (u64)(*s - 'a' + 10);
    else if (base == 16 && *s >= 'A' && *s <= 'F') d = (u64)(*s - 'A' + 10);
    else return -1;
    if (v > (~0UL - d) / base) return -2;
    v = v * base + d; digits++;
  }
  if (!digits) return -1;
  *out = v; return 0;
}
/* Same, with an optional leading '-'. Result must fit in a signed 64-bit long. */
static int w_parse_s64(const char *s, long *out) {
  int neg = 0; u64 m; int r;
  if (*s == '-') { neg = 1; s++; }
  if ((r = w_parse_u64(s, &m))) return r;
  if (neg) { if (m > (u64)W_LONG_MIN) return -2; *out = (long)(0UL - m); }
  else { if (m > (u64)9223372036854775807L) return -2; *out = (long)m; }
  return 0;
}

/* ---- arithmetic ------------------------------------------------------------------------- */
/* 0 ok, -1 bad operator, -2 division by zero, -3 overflow. */
static int w_calc(long a, char op, long b, long *r) {
  switch (op) {
    case '+': return __builtin_add_overflow(a, b, r) ? -3 : 0;
    case '-': return __builtin_sub_overflow(a, b, r) ? -3 : 0;
    case '*': return __builtin_mul_overflow(a, b, r) ? -3 : 0;
    case '/': if (!b) return -2; if (a == W_LONG_MIN && b == -1) return -3; *r = a / b; return 0;
    case '%': if (!b) return -2; if (a == W_LONG_MIN && b == -1) { *r = 0; return 0; } *r = a % b; return 0;
    default: return -1;
  }
}

/* ---- formatting (into caller buffers) --------------------------------------------------- */
static char *w_utoa(u64 v, char b[21]) { int i = 20; b[i] = 0; if (!v) b[--i] = '0'; while (v) { b[--i] = (char)('0' + v % 10); v /= 10; } return b + i; }
static char *w_stoa(long v, char b[22]) {
  u64 m = v < 0 ? 0UL - (u64)v : (u64)v;   /* well-defined even for W_LONG_MIN */
  char t[21]; char *d = w_utoa(m, t); int i = 21; b[i] = 0;
  u64 n = w_strlen(d); while (n) b[--i] = d[--n];
  if (v < 0) b[--i] = '-';
  return b + i;
}
static void w_hex(char *o, u64 v, int digits) { for (int i = 0; i < digits; i++) o[i] = "0123456789abcdef"[(v >> ((digits - 1 - i) * 4)) & 15]; o[digits] = 0; }
/* "S.mmm s" with zero-padded milliseconds; out needs >= 32 bytes. */
static void w_fmt_uptime(char *out, u64 ms) {
  char t[21]; char *s = w_utoa(ms / 1000, t); u64 k = 0;
  while (*s) out[k++] = *s++;
  out[k++] = '.'; u64 f = ms % 1000;
  out[k++] = (char)('0' + f / 100); out[k++] = (char)('0' + (f / 10) % 10); out[k++] = (char)('0' + f % 10);
  out[k++] = ' '; out[k++] = 's'; out[k] = 0;
}

/* ---- command line splitting ------------------------------------------------------------- */
static int w_split(char *s, char **argv, int max) {
  int n = 0;
  while (*s && n < max) { while (*s == ' ') *s++ = 0; if (!*s) break; argv[n++] = s; while (*s && *s != ' ') s++; if (*s) *s++ = 0; }
  return n;   /* every returned token is NUL-terminated; tokens beyond max are dropped, never merged into the last one */
}

/* ---- RAM filesystem --------------------------------------------------------------------- */
#define W_MAXF 32
#define W_NAMEMAX 23
struct w_file { char name[W_NAMEMAX + 1]; char *data; u64 size, cap; int used; };
struct w_fs { struct w_file f[W_MAXF]; };
typedef void *(*w_alloc_fn)(u64);

static struct w_file *wfs_find(struct w_fs *fs, const char *n) {
  for (int i = 0; i < W_MAXF; i++) if (fs->f[i].used && !w_strcmp(fs->f[i].name, n)) return &fs->f[i];
  return 0;
}
/* 0 ok, -1 no free slot, -2 out of memory, -3 bad name (empty or longer than W_NAMEMAX).
 * Atomic: on any failure the filesystem is exactly as it was (no half-created entry, old data intact). */
static int wfs_write(struct w_fs *fs, w_alloc_fn alloc, const char *n, const char *txt) {
  u64 nl = w_strlen(n), l = w_strlen(txt);
  if (!nl || nl > W_NAMEMAX) return -3;
  struct w_file *f = wfs_find(fs, n);
  if (f && f->cap >= l + 1) { w_memcpy(f->data, txt, l + 1); f->size = l; return 0; }   /* reuse: no leak on rewrite */
  struct w_file *slot = f;
  if (!slot) for (int i = 0; i < W_MAXF; i++) if (!fs->f[i].used) { slot = &fs->f[i]; break; }
  if (!slot) return -1;
  char *d = alloc(l + 1); if (!d) return -2;
  w_memcpy(d, txt, l + 1);
  if (!f) { w_memcpy(slot->name, n, nl + 1); slot->used = 1; }
  slot->data = d; slot->size = l; slot->cap = l + 1;
  return 0;
}
static int wfs_rm(struct w_fs *fs, const char *n) {
  struct w_file *f = wfs_find(fs, n); if (!f) return -1;
  f->used = 0; f->data = 0; f->size = 0; f->cap = 0; f->name[0] = 0; return 0;   /* bump allocator: buffer is not reclaimed */
}
#endif
