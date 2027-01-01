# Host Workspace

The optional host workspace is a user-approved `KACS/` directory on a selected internal or external volume.

## STEP 03 implemented behavior

Default policy is **USB Only Mode**: host/internal partitions are not mounted. Explicit permission is required before mounting or creating directories.

### Workspace structure

```text
KACS/
├── Applications/
├── Models/
├── Projects/
├── Cache/
├── Downloads/
└── UserData/
```

The STEP 03 implementation uses these capitalized names (superseding the earlier nested planning sketch). Large/expandable data belongs here or on installed/internal storage; only critical configuration belongs on USB persistence.

### Commands (terminal interface; no desktop UI exists yet)

```text
kacs-storage permissions
kacs-storage host-access safe-read <device> --confirm
kacs-storage host-access workspace <device> --confirm --phrase "ENABLE KACS WORKSPACE"
kacs-storage mount-plan <partition>
kacs-storage mount <partition> <existing-mountpoint> --confirm
kacs-storage workspace-create <partition> <existing-mountpoint> --confirm --phrase "ENABLE KACS WORKSPACE"
kacs-storage host-access revoke --confirm
```

(`python -m storage.kacs_storage ...` from the repository; add `--json` for machine-readable output, `--state-file` to select the permission state file.)

### Rules enforced in code (`storage/kacs_storage/host_access.py`, `fs_safety.py`, `service.py`)

- Never create directories without explicit permission and a separate confirmed workspace creation; mounting never creates missing mount points.
- Host partitions are mounted read-only by default (`ro,nosuid,nodev,noexec`); workspace mode allows `rw,nosuid,nodev` only for the approved device when filesystem safety passes.
- Validate filesystem state before enabling writes: NTFS hibernated/dirty/unknown or missing `ntfsinfo` fails closed to read-only; unsupported filesystems are not mounted; `iso9660`/`squashfs` are read-only.
- Confine workspace paths to `<mount>/KACS/`: reject absolute paths, `..`, drive/root prefixes, and symlink/reparse-point escapes; preflight all targets before creating any directory.
- If the workspace is unavailable or unsafe, use read-only access, USB persistence for critical config, or a temporary session.
- Never touch host EFI, bootloader, OS system directories, or unrelated personal folders; read-only mount options include `noexec`.
- The workspace creation API only creates `Applications`, `Models`, `Projects`, `Cache`, `Downloads`, `UserData` inside `KACS/`.

### Verification and limits

- Executed: unit tests for default denial, permission persistence/revocation, confirmation phrases, read-only host mounts, NTFS hibernation fallback, workspace layout/creation, path traversal rejection, and safe removal (`tests/storage_step03/test_host_workspace_safety.py`). 41 pass; the symlink-escape test is skipped on Windows because symlink creation requires privilege (not executed on Linux yet).
- Not executed: real host mounts, kernel-level write confinement, Windows/NTFS physical mount tests, GUI integration. **API-level path checks are not a kernel security boundary**; enforcing writes-only-inside-`KACS/` at the OS level remains OQ-007.
- Permission state path is configurable (`--state-file` or `KACS_STORAGE_STATE`); on a future installed system the privileged service must own the state file and audit trail.
