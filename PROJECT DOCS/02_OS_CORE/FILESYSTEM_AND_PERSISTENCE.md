# Filesystem and Persistence

Candidate live design: SquashFS read-only base plus OverlayFS writable layer. Candidate persistent storage: ext4, optionally inside LUKS2. Validate persistence behavior, encryption recovery, interrupted shutdown, and full-volume handling.

Do not treat persistence as a backup. Provide export/backup guidance.

## STEP 02 status

- **Implemented / tested live read-only model:** Kali `live-boot` mounts the ISO's `live/filesystem.squashfs` as the read-only root source and provides a disposable writable overlay for the live session. The VM test records the root mount type/source and live medium mount from inside the guest.
- **Planned, not implemented:** persistent storage, LUKS2, persistence configuration, quotas, failed-unlock handling, and recovery remain STEP 03+ work (OQ-003). No persistence boot entry or persistence hook exists in the STEP 02 ISO; the KACS-specific design is still open.
- **Not a backup:** any future persistence feature must still provide export/backup guidance and must not be described as backup.
