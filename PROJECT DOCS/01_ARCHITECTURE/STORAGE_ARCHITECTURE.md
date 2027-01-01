# Storage Architecture

> Last updated: 2026-12-30 (STEP 03). Implementation location: `storage/kacs_storage/` (Python 3 standard library only). No ISO was built in STEP 03.

Storage domains: immutable OS image, USB persistence, optional host KACS workspace, model artifacts, package/browser caches, projects, and evidence.

## 1. STEP 03 operating modes

| Mode | Detection / policy | Current verification |
|---|---|---|
| Live USB without persistence (`live_temporary`) | Live boot without an active persistence store; writable layer is temporary and discarded on reboot; running live medium is identified and protected. | Detection/classification verified with injected fixtures; actual ISO boot not re-tested in STEP 03 (no ISO build). |
| Live USB with persistence (`live_persistent`) | Boot token `persistence`; partition label `persistence`, filesystem ext4 (plain or LUKS); `/persistence.conf` validated; unavailable/locked/invalid persistence falls back to temporary mode with a warning. | Validation/fallback logic verified with injected fixtures; boot/reboot/encryption boot tests not executed. |
| Full installation (`installed`) | Normal Linux root filesystem (not overlay, not persistence); system changes stored directly; package updates use the installed filesystem; no live persistence. | Classification/logic verified with injected fixtures; full install not implemented until STEP 04. |
| Host/internal storage | Not mounted in default USB Only Mode. Explicit permission required for Safe Host Access (read-only) or KACS Workspace. | Policy, NTFS dirty/hibernated fail-closed checks, workspace creation verified with fake runners and temporary directories. |

Running live medium protection: the device/partition hosting `/run/live/medium` (or matching live boot evidence) is flagged `is_running_medium`, refused for mount/unmount/fsck/eject/safe-remove, denied for host permission, and blocked as a STEP 04 install target.

## 2. Module map (`storage/kacs_storage/`)

| Module | Responsibility |
|---|---|
| `models.py` | Shared data models/enums: storage modes, device kinds, persistence status, host access modes, mount decisions, health, install targets, layout validation. |
| `runner.py` | `CommandRunner` abstraction + `SubprocessRunner`; injectable fake runner in tests; no destructive commands. |
| `safety.py` | Typed errors, confirmation/confirmation-phrase helpers, destructive-operation guard (always raises), live-medium path protection. |
| `config.py` | 20 GB OS + 8 GB persistence defaults, environment overrides, capacity validation (ADR-018), capacity text parsing. |
| `persistence.py` | `persistence.conf` parser/validator/renderer, partition validation, encrypted/locked detection, boot persistence availability and safe fallback. |
| `fs_safety.py` | Filesystem compatibility matrix and conservative NTFS hibernation/dirty/unknown checks via `ntfsinfo` (fail-closed). |
| `host_access.py` | Permission state (`usb_only`/`safe_read`/`workspace`), mount policy decisions, mount option construction, workspace structure/path confinement/creation. |
| `detection.py` | `lsblk -J -b` probe, `/proc/cmdline` + `/proc/mounts` inspection, device role classification, running medium detection, persistence detection, free-space probe. |
| `operations.py` | Controlled `mount`, `umount`, safe-removal (`umount` + `sync`), `eject`, read-only `fsck -n`, SMART `smartctl -H -j` parsing. No destructive operations exist. |
| `installer_readiness.py` | Read-only STEP 04 discovery: target metadata, existing OS evidence, filesystem reuse/reformat flags, bootloader mode; running live medium and running installed OS disk are blocked. |
| `service.py` | Facade (`StorageService`) combining probes, policy, operations and permission state for UI/CLI/future controller. |
| `ui.py`, `cli.py`, `__init__.py`, `__main__.py` | Terminal storage interface and CLI (`python -m storage.kacs_storage ...`), all mutations require `--confirm`; workspace requires exact phrase. |

Persistence templates live in `boot/persistence/` (`persistence.conf.example`, `README.md`). They are not yet integrated into an ISO.

## 3. Policy flow

1. Probe read-only (`lsblk`, `/proc/cmdline`, `/proc/mounts`, free space) and load host permission state (default USB Only Mode).
2. Classify devices: Live USB, Persistent USB, Live medium, Installed OS disk, Host/internal storage, External storage, Other.
3. For a mount request, check running-medium protection, filesystem readability/writability safety, and host permission mode; produce a `MountDecision` with explicit options.
4. Only after explicit confirmation does `StorageOperations` invoke `mount -o <options> <device> <existing-mountpoint>` (mountpoint must already exist; never silently created).
5. Unmount/safe-remove/eject reject protected system mount points and running live media; safe removal unmounts known mounts then runs `sync`.
6. Filesystem check is `fsck -n` only on an unmounted, non-live partition; no repair, format, resize, partition, overwrite, or bootloader commands exist.

## 4. Host storage and workspace policy

- Default: **USB Only Mode** — host/internal partitions are not mounted.
- **Safe Host Access**: explicit permission (`host-access safe-read <device> --confirm`) grants read-only mount for the listed device.
- **KACS Workspace**: explicit permission (`host-access workspace <device> --confirm --phrase "ENABLE KACS WORKSPACE"`) allows write policy only for the approved device; actual directories are created only by a separate confirmed `workspace-create` inside `<mount>/KACS/`.
- Workspace structure: `KACS/{Applications,Models,Projects,Cache,Downloads,UserData}`.
- Host NTFS with hibernation/dirty/unknown state (or missing `ntfsinfo`) stays read-only; workspace permission falls back to read-only.
- Writes are confined through the storage API and path validation; **kernel-level confinement beyond this API remains OQ-007 and is not claimed**.

## 5. STEP 04 integration contract

`discover_install_targets(snapshot, uefi_boot=...)` returns per-disk metadata: partitions, existing OS evidence, eligible/blocked flags, running live medium/system disk protection, requires-existing-OS-confirmation, requires-reformat/manual-partitioning flags, and bootloader mode (`uefi`/`bios`). STEP 03 performs discovery only and provides no installer actions. STEP 04 must add partition preview, explicit confirmation, bootloader plan, and destructive-operation protection.

## 6. Verification and limitations

- Executed: 42 STEP 03 unit tests (`tests/storage_step03/`), all using fake runners or temporary directories on Windows; 41 pass, 1 skipped (symlink-creation privilege on Windows).
- Not executed: real Linux block-device probes, actual mount/unmount/eject/SMART/fsck commands, physical USB disconnects, ISO boot with/without persistence, reboot recovery, encrypted persistence unlock, full installation, and STEP 04 installer tests.
- No ISO was built or modified in STEP 03. Boot-image installation of the Python package and service integration remains for the OS/desktop integration steps; there is no desktop UI yet, so the interface is terminal/JSON (`ui.py`, `cli.py`).
- Logging: modules use Python `logging` (`kacs.storage`); CLI enables debug logging on stderr with `--verbose`. No background daemons are started.
