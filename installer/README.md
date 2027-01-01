# KACS OS Installer (STEP 04)

Modular graphical installer for KACS OS. The backend is pure Python 3
(standard library only) and the wizard is GTK3 (`PyGObject`). Both are
installed into the KACS live ISO and started from the **Install KACS OS
(graphical installer)** boot-menu entry (`kacs.installer=1`).

The detailed specification and safety model are in
[INSTALLER_AND_DUAL_BOOT.md](<../PROJECT DOCS/02_OS_CORE/INSTALLER_AND_DUAL_BOOT.md>).

## Layout

| Module | Responsibility |
|---|---|
| `kacs_installer/model.py` | Data model: disks, partitions, operating systems, `PartitionPlan`, `InstallConfig`, canonical digests and confirmation phrases |
| `kacs_installer/discovery.py` | Read-only discovery: `lsblk` JSON, firmware mode (`/sys/firmware/efi`), live-medium detection, existing OS detection (partition contents, ESP inspection, optional `os-prober`) |
| `kacs_installer/planning.py` | Automatic and manual layout planning, free-space allocator, existing-OS preservation checks, plan validation |
| `kacs_installer/partitioner.py` | Executes a validated plan with `parted`, `sgdisk`, `mkfs.*`, `mkswap`, `wipefs`; guarded by an `ExecutionPermit` bound to the plan digest |
| `kacs_installer/mount.py` | Mounts target root/home/ESP/swap, bind mounts `/dev`, `/proc`, `/sys`, `/run` for chroot, cleanup |
| `kacs_installer/base_install.py` | Verifies `/live/filesystem.squashfs` against `/sha256sum.txt` and extracts it (or a guarded rsync fallback from the live root), then cleans live-only user/config artifacts |
| `kacs_installer/system_config.py` | User creation (`useradd`, `chpasswd` via stdin), hostname, locale, keyboard, timezone, NetworkManager connectivity config, `/etc/fstab` |
| `kacs_installer/bootloader.py` | GRUB UEFI (`grub-install`, NVRAM verification via `efibootmgr`, removable fallback only when absent) and BIOS (`i386-pc`) installation, KACS theme, `grub-mkconfig` with os-prober |
| `kacs_installer/verify.py` | Post-install checks (user, filesystems, fstab, bootloader files, GRUB config, surviving OS partitions) |
| `kacs_installer/engine.py` | Orchestrates stages: validate → discover → partition → mount → base → system → bootloader → verify → cleanup; cancellation and progress events |
| `kacs_installer/command_runner.py` | Subprocess wrapper with timeouts, cancellation, dry-run, logging and secret redaction |
| `kacs_installer/install_log.py` | `/var/log/kacs-installer.log` logger with secret redaction (passwords never logged) |
| `kacs_installer/cli.py` | `kacs-installer` CLI: `--list-disks [--json]`, `--print-phrase`, `--execute-config --confirm ... --password-stdin` |
| `kacs_installer/ui/state.py` | GTK-free wizard state and planning helpers (unit-tested on Windows) |
| `kacs_installer/ui/app.py` | GTK3 13-step wizard: Welcome, Language, Keyboard, Network, Installation Type, Storage Device, Partition Configuration, User Account, System Configuration, Summary, Progress, Complete, Reboot |

## Installation modes

- **Erase Disk & Install** — requires `wipe_disk` and CREATE-only entries for the whole target disk.
- **Manual Partitioning** — assign roles to existing partitions (preserve/reuse/format) or allocate new partitions in unallocated space. Existing partitions default to PRESERVE. Formatting/deleting an existing OS partition or a populated ESP requires an explicit overwrite confirmation and sets `allow_os_overwrite`.
- **Dual Boot** — preserves all existing operating system partitions and ESP contents; only creates partitions in unallocated space (no resizing). The existing ESP is reused, not formatted.
- **Install to USB** — separate target USB device; the USB device running the live session is detected and refused.

## Authorization and safety

Destructive work needs all of the following:

1. A valid plan approved by `validate_plan` / `validate_config` (no overlaps, preserved partitions untouched, target exists, not the live medium, sufficient space).
2. An exact confirmation phrase `"{VERB} {disk-name} {sha256[:4]}"` derived from the canonical public configuration (`ERASE`, `INSTALL USB`, `APPLY PLAN`, `DUAL BOOT`).
3. An `ExecutionPermit` whose plan digest is checked again immediately before partitioning.

Passwords are read from the GUI entry or stdin only (`--password-stdin`), passed to `chpasswd` via stdin, and registered with the logger for redaction. Existing `EFI/BOOT` fallback loaders are never overwritten; the removable fallback is installed only when `EFI/BOOT` is absent or empty.

## CLI examples

```bash
kacs-installer --version
kacs-installer --list-disks
kacs-installer --list-disks --json
kacs-installer --print-phrase config.json
kacs-installer --execute-config config.json --confirm "ERASE nvme0n1 1a2b" --password-stdin
kacs-installer --include-loop-devices --list-disks     # testing only
```

`config.json` uses `InstallConfig.to_dict()` (see `model.py`). The CLI
requires root for execution; the GUI is started as root from the live ISO
install entry.

## Tests

- `tests/test_installer_model_planning.py` — model, digest/phrase, planning and validation tests.
- `tests/test_installer_backend.py` — command runner, logging redaction, discovery parsing, base integrity, system config, bootloader, partitioner safety, engine.
- `tests/test_installer_ui_state.py` — wizard state, modes, live USB blocking, dual-boot preservation, manual overwrite confirmation, config phrases.
- `scripts/installer_loop_test.py` — Linux loop-device integration test (run inside WSL2 Kali as root): erase UEFI, dual-boot preserve, manual BIOS reuse, live-source refusal. Uses a guarded executor that refuses non-loop devices.

## Known limitations

- Secure Boot is unsupported (stock Kali kernel is unsigned).
- No automatic partition resizing; dual-boot requires unallocated space.
- No LUKS disk encryption, no LVM, no btrfs/ZFS layouts.
- Base install extracts the live squashfs; it is not a package-by-package network install.
- UEFI NVRAM entry creation requires writable EFI variables; failure is reported rather than hidden.
- Validated on virtual disks/VMs; physical hardware and firmware quirks remain unverified.
