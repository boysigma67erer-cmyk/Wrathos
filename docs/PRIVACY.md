# Privacy
## Implemented (verifiable: read src/wrathinit.c, run `privacy` in the guest)
No telemetry, analytics, advertising ID or update checks exist in the code. Offline by default (no NIC attached). RAM-only: nothing persists. Random hostname per boot. With `--net`: random locally-administered MAC from `getrandom` (falls back to `/dev/urandom`; with no entropy at all the guest stays OFFLINE rather than use a predictable MAC); DHCP then DNS to 9.9.9.9 by default (Quad9 sees your DNS queries). `dns=<ipv4>` overrides it; an empty or invalid value now falls back to the default with a message (previously it wrote an empty nameserver). Memory zeroed on free.
`core_pattern` is piped to `/bin/false`, so crashes do not write core files that could contain memory.
Verification status: DHCP/DNS/MAC logic host-tested; address, route, DNS and a locally-administered MAC are checked in a booted QEMU guest by `tests/net-test.sh` (CI). `dns=` override and IPv6 are not tested in a guest. The `init` committed in the repository predates these changes; CI-built ones include them.
`privacy` (in the guest) now derives every statement from the live system (hostname pattern, block-device mounts, NICs and MACs, sysctls, noexec scratch mounts) instead of printing fixed claims; `secaudit` repeats the checks with PASS/WARN/FAIL. The default resolver 9.9.9.9 is third-party and clear-text (UDP/53): `secaudit` prints it as INFO. The Christmas theme only changes text and the prompt; it makes no connection and reads no data beyond `/proc/cmdline`.
## NOT implemented
Privacy Center UI, permission model/history, camera/mic/location/clipboard controls, hardware indicators, per-app network rules (needs netfilter, a kernel gap), encrypted personal storage, secure credential store, private-DNS (DoT/DoH), tracker blocking.
## Not promised
Anonymity. A network observer still sees your traffic metadata; your host OS sees the VM.
