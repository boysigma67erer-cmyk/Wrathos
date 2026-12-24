/* SPDX-License-Identifier: GPL-2.0-or-later */
/* Host unit tests for bare/wlib.h (the pure logic of the bare-metal kernel).
 * Output: "UT <name> PASS|FAIL" and a final "UNIT DONE pass=N fail=M". */
#include <stdio.h>
#include <string.h>
#include "../../bare/wlib.h"

static int pass, fail;
#define CHECK(name, cond) do { int ok_ = !!(cond); printf("UT %s %s\n", name, ok_ ? "PASS" : "FAIL"); if (ok_) pass++; else fail++; } while (0)

/* bump allocator with a hard limit so out-of-memory can be provoked */
static unsigned char arena[4096]; static unsigned long used, limit = sizeof arena;
static void *balloc(u64 n) { n = (n + 15) & ~15UL; if (used + n > limit) return 0; void *p = arena + used; used += n; return p; }
static void reset_arena(unsigned long lim) { used = 0; limit = lim; memset(arena, 0, sizeof arena); }

static struct w_fs fs;

int main(void) {
  u64 u; long s; char b[32], t[32];

  /* ---- parsing ---- */
  CHECK("parse-u64-decimal", !w_parse_u64("1234", &u) && u == 1234);
  CHECK("parse-u64-hex", !w_parse_u64("0x40080000", &u) && u == 0x40080000UL);
  CHECK("parse-u64-hex-uppercase", !w_parse_u64("0XdeadBEEF", &u) && u == 0xdeadbeefUL);
  CHECK("parse-u64-max", !w_parse_u64("18446744073709551615", &u) && u == ~0UL);
  CHECK("parse-u64-overflow", w_parse_u64("18446744073709551616", &u) == -2);
  CHECK("parse-u64-hex-overflow", w_parse_u64("0x10000000000000000", &u) == -2);
  CHECK("parse-rejects-empty", w_parse_u64("", &u) == -1);
  CHECK("parse-rejects-bare-0x", w_parse_u64("0x", &u) == -1);
  CHECK("parse-rejects-trailing-junk", w_parse_u64("12abc", &u) == -1);   /* old parser returned 13122: hex letters were accepted in decimal */
  CHECK("parse-rejects-hex-letters-in-decimal", w_parse_u64("1a", &u) == -1);
  CHECK("parse-rejects-sign-for-unsigned", w_parse_u64("-1", &u) == -1);
  CHECK("parse-s64-negative", !w_parse_s64("-5", &s) && s == -5);        /* old parser silently returned 0 */
  CHECK("parse-s64-min", !w_parse_s64("-9223372036854775808", &s) && s == W_LONG_MIN);
  CHECK("parse-s64-max", !w_parse_s64("9223372036854775807", &s) && s == 9223372036854775807L);
  CHECK("parse-s64-overflow-pos", w_parse_s64("9223372036854775808", &s) == -2);
  CHECK("parse-s64-overflow-neg", w_parse_s64("-9223372036854775809", &s) == -2);
  CHECK("parse-s64-lone-minus", w_parse_s64("-", &s) == -1);

  /* ---- calc ---- */
  long r = 0;
  CHECK("calc-add", !w_calc(2, '+', 3, &r) && r == 5);
  CHECK("calc-sub-negative-result", !w_calc(3, '-', 10, &r) && r == -7);
  CHECK("calc-mul", !w_calc(-4, '*', 6, &r) && r == -24);
  CHECK("calc-div-truncates", !w_calc(7, '/', 2, &r) && r == 3);
  CHECK("calc-mod", !w_calc(7, '%', 4, &r) && r == 3);
  CHECK("calc-div-by-zero", w_calc(1, '/', 0, &r) == -2);
  CHECK("calc-mod-by-zero", w_calc(1, '%', 0, &r) == -2);
  CHECK("calc-bad-op", w_calc(1, '^', 2, &r) == -1);
  CHECK("calc-add-overflow", w_calc(9223372036854775807L, '+', 1, &r) == -3);
  CHECK("calc-mul-overflow", w_calc(W_LONG_MIN, '*', -1, &r) == -3);
  CHECK("calc-div-minint-by-minus1", w_calc(W_LONG_MIN, '/', -1, &r) == -3);
  CHECK("calc-mod-minint-by-minus1", !w_calc(W_LONG_MIN, '%', -1, &r) && r == 0);

  /* ---- formatting ---- */
  CHECK("utoa-zero", !strcmp(w_utoa(0, b), "0"));
  CHECK("utoa-max", !strcmp(w_utoa(~0UL, b), "18446744073709551615"));
  CHECK("stoa-negative", !strcmp(w_stoa(-42, b), "-42"));
  CHECK("stoa-min", !strcmp(w_stoa(W_LONG_MIN, b), "-9223372036854775808"));   /* old code did r=-r (UB) */
  CHECK("stoa-positive", !strcmp(w_stoa(907, b), "907"));
  w_hex(t, 0xbeef, 8); CHECK("hex-padded", !strcmp(t, "0000beef"));
  w_hex(t, 0xa, 2);    CHECK("hex-byte", !strcmp(t, "0a"));
  w_fmt_uptime(t, 0);      CHECK("uptime-0", !strcmp(t, "0.000 s"));
  w_fmt_uptime(t, 5);      CHECK("uptime-5ms", !strcmp(t, "0.005 s"));
  w_fmt_uptime(t, 1050);   CHECK("uptime-1050ms", !strcmp(t, "1.050 s"));
  w_fmt_uptime(t, 123456); CHECK("uptime-123456ms", !strcmp(t, "123.456 s"));

  /* ---- split ---- */
  { char line[] = "  write  a   hello world "; char *av[8]; int n = w_split(line, av, 8);
    CHECK("split-count", n == 4); CHECK("split-tokens", !strcmp(av[0], "write") && !strcmp(av[3], "world")); }
  { char line[] = "a b c d e"; char *av[3]; CHECK("split-respects-max", w_split(line, av, 3) == 3);
    CHECK("split-last-token-is-not-merged-with-the-rest", !strcmp(av[0], "a") && !strcmp(av[1], "b") && !strcmp(av[2], "c")); }
  { char line[128]; char *av[64]; int i; for (i = 0; i < 127; i++) line[i] = (i & 1) ? ' ' : 'a'; line[127] = 0;
    int n = w_split(line, av, 64); CHECK("split-64-words-fit-a-127-char-line", n == 64 && !strcmp(av[63], "a")); }
  { char line[] = "   "; char *av[3]; CHECK("split-blank-line", w_split(line, av, 3) == 0); }

  /* ---- filesystem ---- */
  memset(&fs, 0, sizeof fs); reset_arena(sizeof arena);
  CHECK("fs-create-and-read", !wfs_write(&fs, balloc, "a.txt", "hello") && !strcmp(wfs_find(&fs, "a.txt")->data, "hello"));
  CHECK("fs-size", wfs_find(&fs, "a.txt")->size == 5);
  CHECK("fs-missing-file", wfs_find(&fs, "nope") == 0);

  { /* old code: >23-char names were stored truncated, so lookup never matched and every write used a new slot */
    const char *long_name = "this-file-name-is-way-too-long-for-the-table";
    int before = 0; for (int i = 0; i < W_MAXF; i++) before += fs.f[i].used;
    int rc1 = wfs_write(&fs, balloc, long_name, "x"), rc2 = wfs_write(&fs, balloc, long_name, "x");
    int after = 0; for (int i = 0; i < W_MAXF; i++) after += fs.f[i].used;
    CHECK("fs-long-name-rejected", rc1 == -3 && rc2 == -3);
    CHECK("fs-long-name-uses-no-slots", before == after);
    CHECK("fs-name-exactly-23-ok", !wfs_write(&fs, balloc, "abcdefghijklmnopqrstuvw", "x") && wfs_find(&fs, "abcdefghijklmnopqrstuvw"));
    CHECK("fs-name-24-rejected", wfs_write(&fs, balloc, "abcdefghijklmnopqrstuvwx", "x") == -3);
    CHECK("fs-empty-name-rejected", wfs_write(&fs, balloc, "", "x") == -3);
  }

  { /* old code leaked a fresh buffer on every overwrite: ~9k rewrites exhausted the 1 MiB heap */
    memset(&fs, 0, sizeof fs); reset_arena(sizeof arena);
    wfs_write(&fs, balloc, "log", "0123456789");
    unsigned long after_first = used; int ok = 1;
    for (int i = 0; i < 1000; i++) if (wfs_write(&fs, balloc, "log", "abcdefghij") ) ok = 0;
    CHECK("fs-rewrite-same-size-does-not-leak", ok && used == after_first);
    CHECK("fs-rewrite-shorter-reuses-buffer", !wfs_write(&fs, balloc, "log", "hi") && used == after_first && !strcmp(wfs_find(&fs, "log")->data, "hi") && wfs_find(&fs, "log")->size == 2);
    CHECK("fs-rewrite-longer-grows", !wfs_write(&fs, balloc, "log", "a considerably longer text than before") && !strcmp(wfs_find(&fs, "log")->data, "a considerably longer text than before"));
  }

  { /* old code: failed allocation left used=1 with data=NULL; `cat` then dereferenced NULL */
    memset(&fs, 0, sizeof fs); reset_arena(32);
    int rc = wfs_write(&fs, balloc, "big", "this text does not fit into thirty-two bytes of arena at all");
    int used_slots = 0; for (int i = 0; i < W_MAXF; i++) used_slots += fs.f[i].used;
    CHECK("fs-oom-reports-error", rc == -2);
    CHECK("fs-oom-leaves-no-half-created-file", used_slots == 0 && wfs_find(&fs, "big") == 0);
    reset_arena(sizeof arena); memset(&fs, 0, sizeof fs);
    wfs_write(&fs, balloc, "keep", "precious");
    limit = used;   /* arena now full */
    int rc2 = wfs_write(&fs, balloc, "keep", "replacement that needs a new, larger buffer");
    CHECK("fs-oom-on-rewrite-keeps-old-data", rc2 == -2 && !strcmp(wfs_find(&fs, "keep")->data, "precious") && wfs_find(&fs, "keep")->size == 8);
  }

  { memset(&fs, 0, sizeof fs); reset_arena(sizeof arena); int rc = 0;
    for (int i = 0; i < W_MAXF; i++) { char nm[8] = "f"; nm[1] = (char)('a' + i % 26); nm[2] = (char)('a' + i / 26); nm[3] = 0; rc |= wfs_write(&fs, balloc, nm, "x"); }
    CHECK("fs-fills-all-slots", rc == 0);
    CHECK("fs-full-table-reports-error", wfs_write(&fs, balloc, "one-more", "x") == -1);
    CHECK("fs-full-table-allows-rewrite", !wfs_write(&fs, balloc, "faa", "y"));
    CHECK("fs-rm-frees-slot", !wfs_rm(&fs, "faa") && !wfs_write(&fs, balloc, "one-more", "x"));
    CHECK("fs-rm-missing", wfs_rm(&fs, "ghost") == -1);
    CHECK("fs-rm-then-find-fails", wfs_find(&fs, "faa") == 0);
  }

  printf("UNIT DONE pass=%d fail=%d\n", pass, fail);
  return fail ? 1 : 0;
}
