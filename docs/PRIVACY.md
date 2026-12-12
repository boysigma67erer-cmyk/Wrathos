# Privacy
## Implemented (verifiable: read src/wrathinit.c, run `privacy` in the guest)
No telemetry, analytics, advertising ID or update checks exist in the code. Offline by default (no NIC attached). RAM-only: nothing persists. Random hostname per boot. With `--net`: random locally-administered MAC from `getrandom` (falls back to `/dev/urandom`; with no entropy at all the guest stays OFFLINE rather than use a predictable MAC); DHCP then DNS to 9.9.9.9 by default (Quad9 sees your DNS queries). `dns=<ipv4>` overrides it; an empty or invalid value now falls back to the default with a message (previously it wrote an empty nameserver). Memory zeroed on free.
`core_pattern` is piped to `/bin/false`, so crashes do not write core files that could contain memory.
Verification status: DHCP/DNS/MAC logic host-tested; address, route, DNS and a locally-administered MAC are checked in a booted QEMU guest by `tests/net-test.sh` (CI). `dns=` override and IPv6 are not tested in a guest. The `init` committed in the repository predates these changes; CI-built ones include them.
## NOT implemented
Privacy Center UI, permission model/history, camera/mic/location/clipboard controls, hardware indicators, per-app network rules (needs netfilter, a kernel gap), encrypted personal storage, secure credential store, private-DNS (DoT/DoH), tracker blocking.
## Not promised
Anonymity. A network observer still sees your traffic metadata; your host OS sees the VM.
