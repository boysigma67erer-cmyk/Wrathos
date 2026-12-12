/* SPDX-License-Identifier: GPL-2.0-or-later */
/* Host-test shims for src/wrathinit.c.
 *
 * The REAL wrathinit.c is #included by the test programs after this header.
 * Every libc entry point that would touch the host (mounts, power, sysctls,
 * console, hostname, mkdir, kill(-1)) is redirected here with a macro, so the
 * production source stays free of test-only #ifdefs.
 *
 * All redirection targets come from environment variables:
 *   WRATH_T_CONSOLE   path used instead of /dev/console (a pty slave)
 *   WRATH_T_CMDLINE   file used instead of /proc/cmdline
 *   WRATH_T_SYSCTL    directory used instead of /proc/sys
 *   WRATH_T_ROOT      directory that replaces / for paths under /etc
 *   WRATH_T_LOG       append-only event log checked by the tests
 *   WRATH_T_NORAND    if set, getrandom() fails with ENOSYS
 *   WRATH_T_URANDOM   file used instead of /dev/urandom
 *   WRATH_T_DHCP_RC   exit status the fake udhcpc "returns" (default 0)
 *
 * Never build this into a real image.
 */
#ifndef WRATH_TEST_STUBS_H
#define WRATH_TEST_STUBS_H
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>
#include <unistd.h>
#include <fcntl.h>
#include <errno.h>
#include <signal.h>
#include <dirent.h>
#include <sys/stat.h>
#include <sys/mount.h>
#include <sys/reboot.h>
#include <sys/random.h>

static void t_log(const char *fmt, ...) {
  const char *p = getenv("WRATH_T_LOG");
  if (!p) return;
  int f = open(p, O_WRONLY | O_APPEND | O_CREAT, 0644);
  if (f < 0) return;
  char b[512];
  va_list ap; va_start(ap, fmt); int n = vsnprintf(b, sizeof b, fmt, ap); va_end(ap);
  if (n > 0 && write(f, b, (size_t)(n < (int)sizeof b ? n : (int)sizeof b - 1)) < 0) {}
  close(f);
}

/* Map a path the init asks for onto its test location. Returns buf or p. */
static const char *t_map(const char *p, char *buf, size_t n) {
  const char *e;
  if (!strcmp(p, "/dev/console") && (e = getenv("WRATH_T_CONSOLE"))) return e;
  if (!strcmp(p, "/proc/cmdline") && (e = getenv("WRATH_T_CMDLINE"))) return e;
  if (!strcmp(p, "/dev/urandom") && (e = getenv("WRATH_T_URANDOM"))) return e;
  if (!strncmp(p, "/proc/sys", 9) && (e = getenv("WRATH_T_SYSCTL"))) { snprintf(buf, n, "%s%s", e, p + 9); return buf; }
  if (!strncmp(p, "/etc/", 5) && (e = getenv("WRATH_T_ROOT"))) { snprintf(buf, n, "%s%s", e, p); return buf; }
  return p;
}

static int t_open(const char *p, int fl, ...) {
  char b[512]; mode_t m = 0;
  if (fl & O_CREAT) { va_list ap; va_start(ap, fl); m = (mode_t)va_arg(ap, int); va_end(ap); }
  return open(t_map(p, b, sizeof b), fl, m);
}
static FILE *t_fopen(const char *p, const char *mode) { char b[512]; return fopen(t_map(p, b, sizeof b), mode); }
static DIR *t_opendir(const char *p) { char b[512]; return opendir(t_map(p, b, sizeof b)); }
static int t_access(const char *p, int m) { char b[512]; return access(t_map(p, b, sizeof b), m); }
static int t_chmod(const char *p, mode_t m) { char b[512]; return chmod(t_map(p, b, sizeof b), m); }
static int t_mount(const char *s, const char *d, const char *f, unsigned long fl, const void *o) {
  (void)fl; (void)o; t_log("MOUNT %s %s %s\n", s ? s : "-", d, f ? f : "-");
  const char *bad = getenv("WRATH_T_FAIL_MOUNT");          /* failure injection: this exact mount point fails */
  if (bad && strcmp(bad, d) == 0) { errno = EPERM; return -1; }
  return 0; }
static int t_mkdir(const char *p, mode_t m) { (void)p; (void)m; return 0; }
static int t_sethostname(const char *n, size_t l) { t_log("HOSTNAME %.*s\n", (int)l, n); return 0; }
static void t_sync(void) {}
static unsigned t_sleep(unsigned s) { (void)s; usleep(2000); return 0; }
static int t_kill(pid_t pid, int sig) {
  if (pid == -1) { t_log("KILLALL %d\n", sig); return 0; }   /* never signal the host */
  return kill(pid, sig);
}
static int t_reboot(int cmd) {
  t_log("REBOOT 0x%08x\n", (unsigned)cmd);
  _exit(0);   /* PID 1 of the throw-away namespace exits; host is untouched */
}
static int t_system(const char *cmd) {
  t_log("SYSTEM %s\n", cmd);
  if (strstr(cmd, "udhcpc")) { const char *rc = getenv("WRATH_T_DHCP_RC"); return rc ? atoi(rc) << 8 : 0; }
  return 0;
}
static ssize_t t_getrandom(void *b, size_t n, unsigned fl) {
  if (getenv("WRATH_T_NORAND")) { errno = ENOSYS; return -1; }
  return getrandom(b, n, fl);
}

#define open        t_open
#define fopen       t_fopen
#define opendir     t_opendir
#define access      t_access
#define chmod       t_chmod
#define mount       t_mount
#define mkdir       t_mkdir
#define sethostname t_sethostname
#define sync        t_sync
#define sleep       t_sleep
#define kill        t_kill
#define reboot      t_reboot
#define system      t_system
#define getrandom   t_getrandom
#define main        wrathinit_main
#endif
