/* SPDX-License-Identifier: GPL-2.0-or-later */
/* PID-1 harness: runs the real wrathinit main loop with host-safe shims.
 * Run it ONLY inside a throw-away pid namespace:
 *     unshare --fork --pid --mount-proc --kill-child ./initharness
 * (tests/host/test_wrathinit.py does exactly that.) */
#include "stubs.h"
#include "../../src/wrathinit.c"
#undef main
int main(void) {
  if (getpid() != 1) { fputs("initharness: refusing to run outside a pid namespace (getpid()!=1)\n", stderr); return 2; }
  return wrathinit_main();
}
