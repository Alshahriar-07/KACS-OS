# Filesystem and Persistence

Candidate live design: SquashFS read-only base plus OverlayFS writable layer. Candidate persistent storage: ext4, optionally inside LUKS2. Validate persistence behavior, encryption recovery, interrupted shutdown, and full-volume handling.

Do not treat persistence as a backup. Provide export/backup guidance.

## STEP 02 status

- **Implemented / tested live read-only model:** Kali `live-boot` mounts the ISO's `live/filesystem.squashfs` as the read-only root source and provides a disposable writable overlay for the live session. The VM test records the root mount type/source and live medium mount from inside the guest.
- **Planned, not implemented:** persistent storage, LUKS2, persistence configuration, quotas, failed-unlock handling, and recovery remain STEP 03+ work (OQ-003). No persistence boot entry or persistence hook exists in the STEP 02 ISO; the KACS-specific design is still open.
- **Not a backup:** any future persistence feature must still provide export/backup guidance and must not be described as backup.

> Note: STEP 02 ISO boot evidence is currently **not recorded** in `build/output/` (no `vm-*` artifacts); see [ISO_BUILD.md](ISO_BUILD.md). STEP 03 did not build or modify any ISO.

## STEP 03 status — persistence and storage code (not ISO-boot-tested)

- **Implemented in code:** `storage/kacs_storage/persistence.py`, `detection.py`, `config.py`, `service.py`, and `boot/persistence/` template.
- **Live temporary mode:** boot detection checks `boot=live`/overlay and the running live medium; without an active persistence store the session is reported `live_temporary` and changes are discarded on reboot.
- **Live persistent mode:** boot token `persistence`; partition label `persistence`; filesystem `ext4` (plain or unlocked LUKS). `/persistence.conf` is parsed for absolute paths, rejects `..`/relative paths and invalid options, and renders selective default paths:
  - `/home`
  - `/etc/NetworkManager/system-connections`
  - `/etc/openvpn`
  - `/etc/wireguard`
  - `/etc/ssh`
  - `/etc/kacs`
  
  These cover user preferences, network, VPN, SSH, and KACS/AI-provider configuration locations; large expandable data (applications, models, cache, projects, downloads) belongs on internal/installed storage, not USB persistence.
- **Encrypted persistence:** partitions with `crypto_LUKS` are detected as `encrypted_locked` with `unlock_required=true`. STEP 03 does not create or unlock LUKS containers; if persistence is requested but locked/unavailable/invalid, detection reports a warning and falls back to `live_temporary` mode.
- **Persistence recovery:** `detection.py` re-detects the persistence partition and validates configuration on each probe (simulated reboot test). Actual persistence recovery after reboot, interrupted shutdown, full-volume behavior, and failed unlock remain **not boot-tested**.
- **Templates:** [boot/persistence/README.md](../../boot/persistence/README.md) and `boot/persistence/persistence.conf.example`. These are not yet installed into an ISO; ISO build was prohibited in STEP 03.
- **Layout:** 20 GB OS + 8 GB persistence is configurable via `KACS_OS_ALLOCATION_GB`, `KACS_PERSISTENCE_ALLOCATION_GB`, `KACS_STORAGE_RESERVE_GB`, `KACS_STORAGE_RESERVE_PERCENT`, `KACS_STORAGE_OVERHEAD_GB`; actual capacity validation rejects the layout on nominal 32 GB USB (ADR-018).
- **Installed mode:** an installed KACS OS is detected from a non-overlay root filesystem and reported `installed`; persistence is not requested or mounted for it.
- **Testing performed:** pure-Python unit tests with injected command/command-line/mount fixtures (`tests/storage_step03/test_detection_and_modes.py`). No ISO boot, VM boot, physical USB, LUKS boot, or reboot recovery was executed in STEP 03.
