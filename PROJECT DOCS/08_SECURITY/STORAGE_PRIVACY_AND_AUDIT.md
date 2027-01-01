# Storage, Privacy, and Audit

Use encrypted persistence where supported. Protect API tokens in an OS credential store or encrypted vault. Redact secrets from logs, command history, crash dumps, and event payloads.

Audit records should identify actor, action, time, target/resource, permission, approval, result, and relevant task ID. Provide user-visible export and deletion controls. Backups must preserve encryption expectations.

## STEP 03 storage safety and privacy implementation

- **Permission state:** host access permission is stored in a local JSON state file (`HostPermission` mode, allowed device paths, UTC approval timestamp, optional note). No credentials or tokens are stored by the storage subsystem. Default state is USB Only Mode when the file is absent.
- **Explicit approvals:** `safe_read` requires `--confirm`; `workspace` requires `--confirm` plus exact phrase `ENABLE KACS WORKSPACE`; workspace directory creation requires a separate `--confirm` plus the same phrase. Revoking host access also requires `--confirm`.
- **Fail-closed filesystem checks:** NTFS hibernation/dirty/unknown states keep host volumes read-only; missing `ntfsinfo` or unparseable output also fails closed to read-only. No hibernation file is deleted and no filesystem repair is attempted (`fsck -n` only).
- **Path confinement at API level:** workspace paths are relative to `<mount>/KACS/`; absolute paths, `..`, drive/root-prefixed paths, and symlink escapes are rejected. Directory creation is preflighted before any `mkdir`. Host system files/bootloaders are never written by STEP 03 code.
- **Live medium protection:** the running live medium cannot be mounted, unmounted, checked, ejected, removed, granted host access, or selected as an installer target.
- **No destructive operations:** format/resize/partition/delete/overwrite/bootloader methods raise `DestructiveOperationBlocked` and are not present as CLI commands.
- **Logging:** `kacs.storage` logs mode/device/path/outcome summaries; it does not log file contents, secrets, or tokens. No audit daemon or tamper-evident audit store is implemented in STEP 03 (OQ-016 remains open).
- **Important limitation:** API-level path checks are not a kernel security boundary. Host-write confinement (for example a mediated mount namespace/controller) and enforcement tests remain OQ-007; encrypted persistence (LUKS) is detected/validated only as locked state, not yet implemented or boot-tested (OQ-003).
- **Verification:** policy and safety behavior verified by unit tests with fake runners/temporary directories (`tests/storage_step03/`); real disk/OS-level and symlink tests on Windows were not fully executed (symlink test skipped due privilege).
