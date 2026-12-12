#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-or-later
# run.sh option handling against a STUB qemu (records its arguments, boots nothing): a typo must never silently
# change the security posture, and WRATH_APPEND must be validated. Proves launcher logic only, not a boot.
here=$(cd "$(dirname "$0")/.." && pwd); t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
mkdir "$t/bin" "$t/w"; cp "$here/run.sh" "$t/w/run.sh"
printf '#!/bin/sh\nprintf "%%s\\n" "$@" > "%s/args"\n' "$t" > "$t/bin/qemu-system-aarch64"; chmod +x "$t/bin/qemu-system-aarch64"
fail=0; ok(){ echo "  PASS  $1"; }; bad(){ echo "  FAIL  $1"; fail=$((fail+1)); }
go(){ rm -f "$t/args"; ( cd "$t/w" && env -u WRATH_APPEND PATH="$t/bin:$PATH" "$@" >"$t/out" 2>&1 ); echo $?; }
append(){ sed -n '/^console=/p' "$t/args"; }

[ "$(go sh run.sh)" = 0 ] && ! append | grep -qw admin && ! append | grep -q 'net=on' && grep -qx -- '-nic' "$t/args" && grep -qx none "$t/args" \
  && ok "default boot is offline and unprivileged" || bad "default boot"
[ "$(go sh run.sh --admin)" = 0 ] && append | grep -qw admin && ok "--admin adds the admin argument" || bad "--admin"
[ "$(go sh run.sh --net)" = 0 ] && append | grep -q 'net=on' && grep -qx user "$t/args" && ok "--net enables net=on and user-mode networking" || bad "--net"
[ "$(go sh run.sh --adnim)" = 2 ] && [ ! -e "$t/args" ] && ok "unknown option is refused before qemu starts" || bad "unknown option"
[ "$(go env MEM=lots sh run.sh)" = 2 ] && [ ! -e "$t/args" ] && ok "non-numeric MEM is refused" || bad "MEM validation"
[ "$(go env WRATH_APPEND=admin=0 sh run.sh)" = 0 ] && append | grep -q 'admin=0' && ok "WRATH_APPEND is appended to the kernel command line" || bad "WRATH_APPEND append"
[ "$(go env 'WRATH_APPEND=x;reboot' sh run.sh)" = 2 ] && [ ! -e "$t/args" ] && ok "WRATH_APPEND with shell/odd characters is refused" || bad "WRATH_APPEND validation"
[ "$(go sh run.sh --help)" = 0 ] && grep -q 'WRATH_APPEND' "$t/out" && [ ! -e "$t/args" ] && ok "--help documents the options and does not start qemu" || bad "--help"
[ $fail = 0 ] && echo "RUN-SH-TEST PASS" || { echo "RUN-SH-TEST FAIL ($fail)"; exit 1; }
