/* SPDX-License-Identifier: GPL-2.0-or-later */
/* Unit tests for the non-signal logic in src/wrathinit.c (cmdline parsing,
 * sysctl hardening, network bring-up, randomness). Output: "UT <name> PASS|FAIL".
 * Everything is redirected into a scratch directory given as argv[1]; the host
 * is never modified. Safe to run as an ordinary user. */
#include "stubs.h"
#include "../../src/wrathinit.c"
/* The source above was compiled against the shims. The test code below wants the real calls. */
#undef main
#undef open
#undef mkdir
#undef chmod
#undef access
#include <sys/wait.h>

static int pass, fail;
static void report(const char *n, int ok, const char *why) {
  printf("UT %s %s%s%s\n", n, ok ? "PASS" : "FAIL", ok || !why ? "" : "  -- ", ok ? "" : (why ? why : ""));
  if (ok) pass++; else fail++;
}
static char tmp[256];
static void P(char *out, size_t n, const char *rel) { snprintf(out, n, "%s/%s", tmp, rel); }
static void mk(const char *rel) {            /* mkdir -p under the scratch dir */
  char q[512]; size_t i; P(q, sizeof q, rel);
  for (i = 1; q[i]; i++) if (q[i] == '/') { q[i] = 0; mkdir(q, 0755); q[i] = '/'; }
  mkdir(q, 0755); }
static void put(const char *rel, const char *txt, mode_t mode) {
  char p[512]; P(p, sizeof p, rel); int f = open(p, O_WRONLY | O_CREAT | O_TRUNC, 0644);
  if (f >= 0) { if (write(f, txt, strlen(txt)) < 0) {} close(f); } chmod(p, mode); }
static void slurp(const char *rel, char *out, size_t n) {
  char p[512]; P(p, sizeof p, rel); out[0] = 0; int f = open(p, O_RDONLY); if (f < 0) return;
  ssize_t r = read(f, out, n - 1); if (r < 0) r = 0; out[r] = 0; close(f); }
static void setcmd(const char *s) { snprintf(cmdline, sizeof cmdline, "%s", s); }
static void reset_env(void) {
  char p[512];
  P(p, sizeof p, "sysctl"); setenv("WRATH_T_SYSCTL", p, 1);
  P(p, sizeof p, "root");   setenv("WRATH_T_ROOT", p, 1);
  P(p, sizeof p, "log");    setenv("WRATH_T_LOG", p, 1);
  unsetenv("WRATH_T_NORAND"); unsetenv("WRATH_T_URANDOM"); unsetenv("WRATH_T_DHCP_RC");
  unlink(p);
}

/* capture stdout of fn() into out */
static void capture(void (*fn)(void), char *out, size_t n) {
  int pf[2]; if (pipe(pf)) return; fflush(stdout);
  int saved = dup(1); dup2(pf[1], 1); close(pf[1]);
  fn();
  dup2(saved, 1); close(saved);
  ssize_t r = read(pf[0], out, n - 1); if (r < 0) r = 0; out[r] = 0; close(pf[0]);
}

static void t_karg(void) {
  char v[64];
  setcmd("console=ttyAMA0 quiet net=on dns=1.1.1.1 admin");
  report("karg-finds-key-with-value", karg("net", v, sizeof v) && !strcmp(v, "on"), v);
  report("karg-finds-dns-value", karg("dns", v, sizeof v) && !strcmp(v, "1.1.1.1"), v);
  report("karg-bare-flag-has-empty-value", karg("admin", v, sizeof v) && v[0] == 0, v);
  report("karg-bare-flag-quiet", karg("quiet", v, sizeof v) && v[0] == 0, v);
  report("karg-no-prefix-match", !karg("ne", v, sizeof v) && !karg("netx", v, sizeof v), "matched a prefix/extension");
  setcmd("foo=net=on");
  report("karg-no-match-inside-value", !karg("net", v, sizeof v), "matched text inside another value");
  setcmd("   net=on    quiet   ");
  report("karg-tolerates-extra-spaces", karg("net", v, sizeof v) && !strcmp(v, "on") && karg("quiet", v, sizeof v), v);
  setcmd("");
  report("karg-empty-cmdline", !karg("net", v, sizeof v), "matched on empty cmdline");
  setcmd("dns=");
  report("karg-empty-value", karg("dns", v, sizeof v) && v[0] == 0, v);
  /* The kernel hands init up to COMMAND_LINE_SIZE (2048 on arm64) bytes; a 1 KiB buffer silently dropped
     "admin"/"net=on" placed late on a long command line. */
  { static char big[1800]; memset(big, 'x', sizeof big - 1); big[sizeof big - 1] = 0;
    memcpy(big + sizeof big - 1 - 7, " net=on", 7); setcmd(big);
    report("karg-sees-late-arguments-on-a-long-command-line", sizeof cmdline >= 2048 && karg("net", v, sizeof v) && !strcmp(v, "on"), "argument past 1 KiB was lost"); }
  setcmd("x=abcdefghijklmnopqrstuvwxyz");
  char small[8]; report("karg-truncates-safely", karg("x", small, sizeof small) && strlen(small) == 7 && !strcmp(small, "abcdefg"), small);
}

static void t_harden(void) {
  static const char *ifs[] = { "all", "default", "eth0", "lo" };
  char rel[128];
  mk("sysctl/kernel"); mk("sysctl/kernel/yama"); mk("sysctl/fs"); mk("sysctl/net/ipv4");
  put("sysctl/kernel/core_pattern", "core\n", 0644);
  put("sysctl/kernel/kptr_restrict", "0\n", 0644);
  put("sysctl/kernel/yama/ptrace_scope", "0\n", 0644);
  put("sysctl/net/ipv4/icmp_echo_ignore_all", "0\n", 0644);
  for (unsigned i = 0; i < sizeof ifs / sizeof *ifs; i++) {
    snprintf(rel, sizeof rel, "sysctl/net/ipv4/conf/%s", ifs[i]); mk(rel);
    const char *keys[] = { "accept_redirects", "send_redirects", "accept_source_route", "rp_filter", "secure_redirects" };
    for (unsigned k = 0; k < sizeof keys / sizeof *keys; k++) { snprintf(rel, sizeof rel, "sysctl/net/ipv4/conf/%s/%s", ifs[i], keys[k]); put(rel, "1\n", 0644); }
  }
  harden();
  char v[64];
  slurp("sysctl/kernel/kptr_restrict", v, sizeof v);        report("harden-kptr_restrict", !strncmp(v, "2", 1), v);
  slurp("sysctl/kernel/yama/ptrace_scope", v, sizeof v);     report("harden-ptrace_scope", !strncmp(v, "3", 1), v);
  slurp("sysctl/net/ipv4/icmp_echo_ignore_all", v, sizeof v); report("harden-icmp_echo_ignore_all", !strncmp(v, "1", 1), v);
  slurp("sysctl/kernel/core_pattern", v, sizeof v);
  /* A 0-byte write() to a procfs sysctl is a no-op in the kernel, so writing "" cannot disable core dumps. */
  report("harden-core_pattern-disabled", v[0] == '|', v[0] == '|' ? "" : "core_pattern left unchanged");
  int ok = 1; char why[128] = "";
  for (unsigned i = 0; i < sizeof ifs / sizeof *ifs; i++) {
    snprintf(rel, sizeof rel, "sysctl/net/ipv4/conf/%s/accept_redirects", ifs[i]); slurp(rel, v, sizeof v);
    if (strncmp(v, "0", 1)) { ok = 0; snprintf(why, sizeof why, "conf/%s/accept_redirects still %.1s", ifs[i], v); break; }
  }
  /* accept_redirects uses OR(all, iface) on a non-forwarding host, so 'all' alone does nothing */
  report("harden-accept_redirects-every-interface", ok, why);
  ok = 1; why[0] = 0;
  for (unsigned i = 0; i < sizeof ifs / sizeof *ifs; i++) {
    snprintf(rel, sizeof rel, "sysctl/net/ipv4/conf/%s/send_redirects", ifs[i]); slurp(rel, v, sizeof v);
    if (strncmp(v, "0", 1)) { ok = 0; snprintf(why, sizeof why, "conf/%s/send_redirects still %.1s", ifs[i], v); break; } }
  report("harden-send_redirects-every-interface", ok, why);
}

static void do_net(void) { setup_net(); }
static void t_net(void) {
  char out[1024], v[256];
  mk("root/etc"); mk("sysctl");
  put("root/etc/resolv.conf", "", 0644);
  put("root/etc/udhcpc.script", "#!/bin/sh\n", 0644);   /* the shipped bug: not executable */

  setcmd("quiet");
  reset_env(); capture(do_net, out, sizeof out);
  report("net-offline-by-default", strstr(out, "OFF") != 0, out);

  setcmd("net=on");
  reset_env(); capture(do_net, out, sizeof out); slurp("root/etc/resolv.conf", v, sizeof v);
  report("net-default-dns", !strcmp(v, "nameserver 9.9.9.9\n"), v);

  setcmd("net=on dns=1.1.1.1");
  reset_env(); put("root/etc/resolv.conf", "", 0644); capture(do_net, out, sizeof out); slurp("root/etc/resolv.conf", v, sizeof v);
  report("net-custom-dns", !strcmp(v, "nameserver 1.1.1.1\n"), v);

  setcmd("net=on dns");
  reset_env(); put("root/etc/resolv.conf", "", 0644); capture(do_net, out, sizeof out); slurp("root/etc/resolv.conf", v, sizeof v);
  report("net-bare-dns-keeps-default", !strcmp(v, "nameserver 9.9.9.9\n"), v);

  setcmd("net=on dns=");
  reset_env(); put("root/etc/resolv.conf", "", 0644); capture(do_net, out, sizeof out); slurp("root/etc/resolv.conf", v, sizeof v);
  report("net-empty-dns-keeps-default", !strcmp(v, "nameserver 9.9.9.9\n"), v);

  { static const char *const good[] = { "1.1.1.1", "9.9.9.9", "10.0.2.3", "2606:4700:4700::1111", "::1", 0 };
    int ok = 1; const char *why = "";
    for (int i = 0; good[i]; i++) {
      char c[128], want[128]; snprintf(c, sizeof c, "net=on dns=%s", good[i]); setcmd(c); snprintf(want, sizeof want, "nameserver %s\n", good[i]);
      reset_env(); put("root/etc/resolv.conf", "", 0644); capture(do_net, out, sizeof out); slurp("root/etc/resolv.conf", v, sizeof v);
      if (strcmp(v, want)) { ok = 0; why = good[i]; break; } }
    report("net-valid-v4-and-v6-dns-accepted", ok, why); }

  setcmd("net=on");
  reset_env(); put("root/etc/udhcpc.script", "#!/bin/sh\n", 0644); capture(do_net, out, sizeof out);
  { struct stat st; char p[512]; P(p, sizeof p, "root/etc/udhcpc.script");
    report("net-udhcpc-script-is-executable", stat(p, &st) == 0 && (st.st_mode & 0111), "udhcpc cannot exec a non-executable script, so no IP/route would ever be configured"); }

  setenv("WRATH_T_DHCP_RC", "1", 1); put("root/etc/resolv.conf", "", 0644);
  capture(do_net, out, sizeof out);
  report("net-dhcp-failure-is-reported", strstr(out, "FAIL") != 0 || strstr(out, "fail") != 0, out);
  unsetenv("WRATH_T_DHCP_RC");

  reset_env(); setenv("WRATH_T_NORAND", "1", 1); setenv("WRATH_T_URANDOM", "/nonexistent/urandom", 1);
  mk("root/etc"); put("root/etc/resolv.conf", "", 0644); capture(do_net, out, sizeof out);
  report("net-refuses-predictable-mac-without-entropy", strstr(out, "ON") == 0, out);
}

static void t_dns_off_and_eof(void) {
  char out[1024], v[256];
  static const char *const none[] = { "off", "dead", "....", "1.2.3", "::::", "ffff.ffff", "999.999.999.999", "1.1.1.1.1", "0.0.0.0", "::", 0 };
  int ok = 1; const char *why = "";
  for (int i = 0; none[i]; i++) {
    char c[128]; snprintf(c, sizeof c, "net=on dns=%s", none[i]); setcmd(c);
    reset_env(); put("root/etc/resolv.conf", "nameserver 9.9.9.9\n", 0644); capture(do_net, out, sizeof out); slurp("root/etc/resolv.conf", v, sizeof v);
    if (strstr(v, "nameserver") || !strstr(out, "DNS off")) { ok = 0; why = none[i]; break; } }
  report("net-dns-off-or-invalid-configures-no-resolver", ok, why);
  setcmd("net=on"); reset_env(); put("root/etc/resolv.conf", "", 0644); capture(do_net, out, sizeof out); slurp("root/etc/resolv.conf", v, sizeof v);
  report("net-without-dns-argument-uses-the-default", !strcmp(v, "nameserver 9.9.9.9\n"), v);
  /* a console at EOF must be retried more and more slowly */
  int saved = dup(0), nul = open("/dev/null", O_RDONLY); dup2(nul, 0); close(nul);
  time_t t0 = time(0); int k1 = menu_key(), k2 = menu_key(); time_t dt = time(0) - t0;
  dup2(saved, 0); close(saved);
  report("menu-eof-backs-off", k1 == 0 && k2 == 0 && eof_wait == 4 && dt >= 2, "delay did not grow");
}

static void t_rand(void) {
  char o[32];
  reset_env(); randhex(o, 6);
  report("randhex-length", strlen(o) == 12, o);
  char o2[32]; randhex(o2, 6);
  report("randhex-differs-between-calls", strcmp(o, o2) != 0, o);
  /* getrandom unavailable -> must fall back to /dev/urandom, never to uninitialised stack */
  put("urandom.bin", "\x01\x02\x03\x04\x05\x06\x07\x08", 0644);
  { char p[512]; P(p, sizeof p, "urandom.bin"); setenv("WRATH_T_URANDOM", p, 1); }
  setenv("WRATH_T_NORAND", "1", 1);
  memset(o, 0, sizeof o); randhex(o, 6);
  report("randhex-falls-back-to-urandom", !strcmp(o, "010203040506"), o);
}

int main(int argc, char **argv) {
  if (argc < 2) { fputs("usage: unit_wrathinit <scratch-dir>\n", stderr); return 2; }
  snprintf(tmp, sizeof tmp, "%s", argv[1]); mkdir(tmp, 0755);
  reset_env();
  t_karg(); t_harden(); t_net(); t_dns_off_and_eof(); t_rand();
  printf("UNIT DONE pass=%d fail=%d\n", pass, fail);
  return fail ? 1 : 0;
}
