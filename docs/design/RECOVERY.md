# Wrath Recovery (design only: nothing here is implemented)

## Why there is nothing to recover yet
WrathOS runs from RAM and writes nothing: a reboot already restores the shipped state. Recovery becomes meaningful with persistent storage or an installed image.

## What exists today (not a recovery system)
`admin` boot argument (root shell), `selftest`, `secaudit`, the power menu. The `admin` shell has no authentication; whoever controls the boot command line controls the system.

## Design, in order of dependency
1. **Persistent data volume** (`DM_CRYPT`, ext4): passphrase at boot, never stored; RAM-only stays the default.
2. **Signed images and two slots** (A/B): the previous image stays bootable; a slot is marked good only after `selftest` passes.
3. **Recovery mode** (`mode=recovery`): starts without mounting the data volume; offers: verify the image signature and `secaudit`, inspect and check the file system read-only, back up to a second disk, switch slot, and, only after an explicit typed confirmation, reset data.
4. **Boot failure report**: kernel log kept in a reserved RAM region (`pstore`), shown in recovery, never uploaded.

## Rules
Never erase or reformat without typed confirmation naming the volume. Read-only checks first. No network by default. Recovery cannot bypass encryption.

## Open questions
Where the signing public key lives without verified boot (a key inside the image protects against corruption, not against an attacker who can replace the image). Testing: QEMU with a throw-away disk only.
