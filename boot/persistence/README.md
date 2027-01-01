# KACS OS Live Persistence (STEP 03)

Status: **Implemented/configured in code; boot verification blocked** because
STEP 03 must not build an ISO and no VM boot test was run.

## Boot selection

The GRUB live entries use a token (`persistence`) on the kernel command line to
request persistence:

- No `persistence` token: live temporary session (writable overlay in RAM; data
  is discarded on reboot).
- `persistence` token: KACS storage detection validates the partition labelled
  `persistence` on the boot medium and reports `active` only if it is valid.
  If it is missing, encrypted and locked, or invalid, boot falls back to
  temporary live mode with a warning (handled by live-boot / storage policy).

## Persistence partition requirements

- Label: `persistence`
- Filesystem: ext4 (unlocked LUKS ext4 is detected as encrypted; locked LUKS is
  reported as `encrypted_locked` and requires unlocking by live-boot)
- Config file: `/persistence.conf`
- Template: `boot/persistence/persistence.conf.example`

The 20 GB OS + 8 GB persistence allocation is configurable
(`KACS_OS_ALLOCATION_GB`, `KACS_PERSISTENCE_ALLOCATION_GB`,
`KACS_STORAGE_RESERVE_GB`, `KACS_STORAGE_RESERVE_PERCENT`,
`KACS_STORAGE_OVERHEAD_GB`) and must pass actual capacity validation (ADR-018:
not approved on nominal 32 GB USB).

## Not yet verified

- Actual ISO boot with `persistence` token.
- Reboot recovery of user/network/VPN/AI/SSH settings.
- Encrypted persistence boot integration.
- Creating the partition/layout (STEP 04 installer; STEP 03 performs no
  formatting or partitioning).
