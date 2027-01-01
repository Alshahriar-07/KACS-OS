# Hardware, Storage, and Network Services

Hardware service reports device/driver state. Storage service manages mount state and quotas. Network service reports interfaces, DNS, routes, VPN, and firewall state.

Each service needs explicit ownership, privilege, API schema, error handling, audit events, and integration tests. Do not report a security state as active unless it is verified from the system.

## STEP 03 storage service (implemented as a library/CLI, not yet an installed daemon)

- **Location:** `storage/kacs_storage/` (`service.py` facade; `detection.py`, `host_access.py`, `operations.py`, `installer_readiness.py`, `persistence.py`, `fs_safety.py`, `ui.py`, `cli.py`).
- **Running mode:** on-demand invocation only (`python -m storage.kacs_storage ...` or library import); no background daemon or systemd unit is added in STEP 03.
- **Probes (read-only):** `lsblk -J -b`, `/proc/cmdline`, `/proc/mounts`, free space via `statvfs`, optional `ntfsinfo -m`, optional `smartctl -H -j`.
- **Controlled actions (explicit confirmation required):** `mount -o ...` (existing mount point only), `umount`, safe removal (`umount` + `sync`), `eject`, read-only `fsck -n`, permission grant/revoke, workspace creation.
- **Audit/logging:** Python `logging` logger `kacs.storage` records probe summaries and mutating actions (device/path/mode), not secrets; CLI `--verbose` writes debug logs to stderr. Persistent audit trail/controller integration remains later work.
- **Not offered:** format, partition, resize, overwrite, bootloader modification, LUKS creation/unlock, or automated installation. `DestructiveOperationGuard` rejects such calls explicitly.
- **Limitations:** STEP 03 did not build an ISO, so the module is not installed in the live image; storage policy is verified by host unit tests with injected runners. Real Linux command execution, physical hardware, and kernel-level workspace confinement (OQ-007) remain unverified.
