#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-or-later
# Tests the real pin/verify/extract code of build.sh (the text between "pinned()" and "# 1. BusyBox") against
# local file:// "mirrors": a wrong hash is refused, a later good mirror is used, a corrupted cache is discarded,
# an unpinned name is refused, a stale or foreign extracted tree is replaced. No network needed.
set -u
here=$(cd "$(dirname "$0")/.." && pwd)
t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
fail=0; ok() { echo "  PASS  $1"; }; bad() { echo "  FAIL  $1"; fail=$((fail+1)); }

# extract the functions under test straight from build.sh so the test cannot drift from the code
sed -n '/^pinned() {/,/^# 1\. BusyBox/p' "$here/build.sh" | sed '$d' > "$t/funcs.sh"
[ -s "$t/funcs.sh" ] || { echo "FAIL: could not extract fetch() from build.sh"; exit 1; }

mkdir -p "$t/up/good-1.0" "$t/up/evil-1.0"
echo "real"  > "$t/up/good-1.0/file.txt"; echo "evil" > "$t/up/evil-1.0/file.txt"
tar -C "$t/up" -czf "$t/good.tgz" good-1.0
tar -C "$t/up" -czf "$t/evil.tgz" evil-1.0   # same name below, different content
GOOD=$(sha256sum "$t/good.tgz" | cut -d' ' -f1)

# run NAME [URL...] in a fresh shell that has only the build.sh functions
run() { ( set -euo pipefail; ROOT=$t/root; W=$t/root/work; DL=$W/dl; die() { echo "build.sh: $*" >&2; exit 1; }
          mkdir -p "$DL"; cd "$W"; . "$t/funcs.sh"; fetch "$@" ) >"$t/out" 2>&1; }

mkdir -p "$t/root/work"
printf '# comment line\n%s  pkg.tgz\n' "$GOOD" > "$t/root/sources.sha256"

run pkg.tgz pkgdir "file://$t/good.tgz" && [ "$(cat "$t/root/work/pkgdir/file.txt")" = real ] \
  && [ "$(cat "$t/root/work/pkgdir/.wrath-src-sha256")" = "$GOOD" ] && ok "good tarball is verified, extracted and stamped" || bad "good tarball"

rm -rf "$t/root/work"; mkdir -p "$t/root/work"
run pkg.tgz pkgdir "file://$t/evil.tgz" && bad "tampered tarball accepted" \
  || { grep -q "mismatch" "$t/out" && [ ! -e "$t/root/work/pkgdir" ] && ok "tampered tarball refused, nothing extracted"; } || bad "tampered tarball not refused cleanly"

rm -rf "$t/root/work"; mkdir -p "$t/root/work"
run pkg.tgz pkgdir "file://$t/evil.tgz" "file://$t/good.tgz" && [ "$(cat "$t/root/work/pkgdir/file.txt")" = real ] \
  && ok "falls through to the next mirror when the first is wrong" || bad "mirror fall-through"

rm -rf "$t/root/work"; mkdir -p "$t/root/work"
run pkg.tgz pkgdir "file://$t/does-not-exist.tgz" && bad "missing mirror accepted" || ok "unreachable mirror alone is an error"

# corrupted cache is discarded and refetched
rm -rf "$t/root/work"; mkdir -p "$t/root/work"; run pkg.tgz pkgdir "file://$t/good.tgz"
echo junk >> "$t/root/work/dl/pkg.tgz"; rm -rf "$t/root/work/pkgdir"
run pkg.tgz pkgdir "file://$t/good.tgz" && grep -q "does not match its pinned hash" "$t/out" \
  && [ "$(sha256sum "$t/root/work/dl/pkg.tgz" | cut -d' ' -f1)" = "$GOOD" ] && ok "corrupted cached tarball is discarded and refetched" || bad "corrupted cache"

# a tree with a foreign stamp (or none) is not trusted
echo tampered > "$t/root/work/pkgdir/file.txt"; echo wrong > "$t/root/work/pkgdir/.wrath-src-sha256"
run pkg.tgz pkgdir "file://$t/good.tgz" && [ "$(cat "$t/root/work/pkgdir/file.txt")" = real ] && ok "tree with a wrong stamp is re-extracted" || bad "stale tree reused"
rm "$t/root/work/pkgdir/.wrath-src-sha256"; echo tampered > "$t/root/work/pkgdir/file.txt"
run pkg.tgz pkgdir "file://$t/good.tgz" && [ "$(cat "$t/root/work/pkgdir/file.txt")" = real ] && ok "unstamped tree is re-extracted" || bad "unstamped tree reused"

# a correctly stamped tree is reused (no needless re-extract)
echo kept > "$t/root/work/pkgdir/marker"
run pkg.tgz pkgdir "file://$t/good.tgz" && [ -e "$t/root/work/pkgdir/marker" ] && ok "correctly stamped tree is reused" || bad "valid tree not reused"

# unpinned name: fail closed
run other.tgz otherdir "file://$t/good.tgz" && bad "unpinned name accepted" || { grep -q "no pinned SHA-256" "$t/out" && ok "unpinned name refused"; } || bad "unpinned message"

# the real pin file is well-formed
awk '$1 !~ /^#/ && NF { if ($1 !~ /^[0-9a-f]{64}$/ || NF != 2) bad=1; n++ } END { exit (bad || n < 2) }' "$here/sources.sha256" \
  && ok "sources.sha256 is well-formed (64-hex hash, name)" || bad "sources.sha256 malformed"
grep -q 'fetch linux-6.6.tar.xz' "$here/build.sh" && grep -q 'fetch busybox-1.36.1.tar.bz2' "$here/build.sh" \
  && ok "build.sh fetches both pinned tarballs" || bad "build.sh does not fetch the pinned names"

[ $fail = 0 ] && echo "BUILD-FETCH-TEST PASS" || { echo "BUILD-FETCH-TEST FAIL ($fail)"; exit 1; }
