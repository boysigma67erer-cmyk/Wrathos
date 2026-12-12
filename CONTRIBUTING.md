# Contributing

1. Read `docs/STATUS.md` (what is real) and `docs/KNOWN_ISSUES.md`. No fake features: a change that adds a feature adds a test, and docs say what was and was not tested.
2. Run `sh tests/host-tests.sh` before pushing (needs a C compiler and python3; the PID-1 suite also needs root + `unshare`). CI runs the same plus QEMU boot, networking and bare-kernel tests; **all CI test steps are mandatory** — never add `continue-on-error` to hide a failing test.
3. A bug fix comes with a regression test that fails on the old code. Say in the commit message what the root cause was.
4. One topic per pull request. Keep working code; avoid rewrites.
5. Original files carry `SPDX-License-Identifier: GPL-2.0-or-later`; by contributing you agree your change is under that license (owner to confirm, see NOTICE.md).
6. Security issues: do not open a public issue — see `.github/SECURITY.md`.
7. Never test on a physical device automatically; nothing in this repository unlocks, roots, flashes or erases a phone.
