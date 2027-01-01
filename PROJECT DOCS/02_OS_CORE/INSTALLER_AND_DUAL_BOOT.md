# Installer and Dual-Boot

**Status: IMPLEMENTED (STEP 04 prototype; unit/loop/GUI/virtual-machine tested with the documented limits below).**
This document specifies the KACS OS installer, its safety model, supported
configurations, and the evidence behind the status. Source code lives in
[`installer/kacs_installer/`](../../installer/kacs_installer) with a short
developer overview in [`installer/README.md`](../../installer/README.md).

## 1. Technology decision (OQ-002)

Kali Live Build produces a live image; KACS needed an install path inside that
image that satisfies ADR-003 (menu offers Live/Persistent Use and Install KACS
OS) and ADR-004 (dual-boot safety). STEP 04 implements a KACS-specific modular
Python backend with a GTK3 wizard, installed into the live ISO and started from
the **Install KACS OS (graphical installer)** boot-menu entry
(`kacs.installer=1`).

- This **resolves the prototype technology question in OQ-002** for the KACS
  live image: no Calamares or Debian Installer stage is used (`--debian-installer none`
  remains in the worktree config).
- OQ-002 is **not fully closed**: physical-hardware testing, Windows/Linux
  real-installation dual-boot validation, release packaging, and code
  ownership review remain open.
- OQ-005 (UEFI + legacy BIOS scope) remains open; both firmware paths are
  implemented and VM-tested separately, but physical firmware is unverified.
- OQ-004 (Secure Boot) remains unsupported: the stock Kali kernel is unsigned.

## 2. Architecture

```text
GTK3 wizard (ui/app.py)  ──  WizardState (ui/state.py, pure Python)
        │                           │
        └──────────────┬────────────┘
                       ▼
                 InstallConfig + PartitionPlan (model.py)
                       │  validate_config / validate_plan (validation.py, planning.py)
                       ▼
                 InstallerEngine (engine.py)
                       │  exact phrase → Authorization → ExecutionPermit (plan digest)
        ┌──────────────┼───────────────┬───────────────┬───────────────┬─────────────┐
        ▼              ▼               ▼               ▼               ▼             ▼
   Discovery      Partitioner     TargetMounts    BaseInstaller   SystemConfig   BootloaderManager
  (discovery.py) (partitioner.py)  (mount.py)    (base_install.py) (system_config) (bootloader.py)
                                                                                        │
                                                                                  Verifier (verify.py)
```

Supporting modules: `command_runner.py` (subprocess wrapper with timeout,
cancellation, dry-run, logging, secret redaction), `install_log.py`
(`/var/log/kacs-installer.log`, registered secrets are redacted), `errors.py`,
`cli.py`, `__main__.py`.

### 2.1 Discovery (read-only)

- `lsblk --json -b -O` (plus `parted` fallback) enumerates disks and
  partitions with sizes, models, transport (`nvme`, `usb`, `sata`, `virtio`),
  partition tables, filesystems, labels, UUIDs, mountpoints, ESP type GUIDs.
- Firmware mode is read from `/sys/firmware/efi` (`uefi` or `bios`); the
  installer never assumes UEFI.
- The running live medium is identified from `/proc/cmdline` /
  `/proc/mounts` / `/run/live/medium` (disk, partition, mount). The live source
  disk is marked ineligible and refused as an install target.
- Existing operating systems are detected by temporarily mounting partitions
  **read-only** and inspecting `/etc/os-release` (Linux), `Windows/System32`
  markers or `bootmgr` + `Boot/` (Windows), BitLocker type, and ESP contents
  (`EFI/Microsoft/Boot/bootmgfw.efi`, `EFI/BOOT/BOOTX64.EFI`, EFI directories).
  `os-prober` can be consulted additionally (`--os-prober`, and the GUI runs
  discovery with it when available). Inspections are always read-only.

### 2.2 Planning (no writes)

- `plan_erase_disk`: single layout over the entire disk.
- `plan_dual_boot`: preserves every existing partition and only allocates
  partitions inside unallocated space (no resizing, no shrinking). Existing
  ESPs are reused, never formatted. A separate blank disk can be targeted
  while the existing OS remains on another disk.
- `build_manual_plan`: assigns roles to existing partitions (`preserve`,
  `reuse`, `format`, `delete`) or creates missing partitions in unallocated
  space. Existing partitions default to `preserve`; `format`/`delete` of an
  existing OS or populated ESP requires `allow_os_overwrite=True` and an
  explicit overwrite confirmation in the UI.
- `validate_plan` rejects overlapping entries, entries outside unallocated
  space, writes to preserved/OS partitions without overwrite authorization,
  targets that are the live medium, missing required root (+ ESP for UEFI,
  BIOS Boot partition for GPT/BIOS), insufficient root/ESP/swap sizes, and
  firmware/partition-table mismatches. Partition tables are respected (GPT and
  MBR/msdos; never silently converted).

### 2.3 Layout rules

| Firmware / table | Partitions created by automatic layouts |
|---|---|
| UEFI + GPT | ESP (default 512 MiB, vfat, `/boot/efi`), root (ext4, `/`, ≥ 8 GiB, remaining space), optional `/home` (ext4), optional swap (default 2 GiB) |
| BIOS + GPT | BIOS Boot partition (1 MiB, no filesystem), root, optional `/home`, optional swap |
| BIOS + MBR | Root, optional `/home`, optional swap; GRUB embeds in the post-MBR gap |

All new partitions are 1 MiB aligned. Automatic dual-boot requires enough
free unallocated space; it refuses rather than resizing existing partitions.
Manual UEFI plans reuse an existing ESP (`reuse`, not formatted) when no ESP
is explicitly assigned. Supported filesystems: ext4 (root/home), vfat (ESP),
linux-swap. No LUKS, LVM, btrfs or ZFS in STEP 04.

### 2.4 Wizard (13 steps)

`Welcome` → `Language` → `Keyboard` → `Network` → `Installation Type` →
`Storage Device` → `Partition Configuration` → `User Account` → `System
Configuration` → `Summary` → `Progress` → `Complete` → `Reboot`.

- GTK3, dark KACS palette (`#0C1116` background, `#00CDF7` accent), original
  `Assest/icon.png` used unmodified as the header icon (from
  `/usr/share/kacs/assets/icon.png` in the ISO).
- Disk map widget draws proportional partition bars with role/OS coloring;
  manual editor assigns roles/format flags; overwrite warnings require an
  explicit checkbox confirmation; Summary requires typing the exact
  confirmation phrase before **Install KACS OS** is enabled.
- Network page reads NetworkManager state (`nmcli` read-only) and informs about
  offline installation; no network is required because the base comes from the
  verified live medium.
- User password is entered masked in the GUI, never written to logs/config;
  it is passed to `chpasswd` via stdin inside the target chroot.
- Progress page shows stage, percent, message, and log tail, with cancellation
  at safe command boundaries (before partition writes start, cancellation is
  refused once partitioning begins; later stages cancel at the next command
  boundary and clean up mounts).
- Complete page runs post-install verification and shows per-check results;
  Reboot page offers reboot/poweroff and reminds to remove the install medium.

### 2.5 Base system installation

- The live root is verified against the medium's `sha256sum.txt` entry for
  `/live/filesystem.squashfs` (when present; missing manifest entry is logged
  as a warning and the squashfs superblock is still checked). A hash mismatch
  aborts **before** any extraction.
- `unsquashfs` extracts the verified squashfs onto the mounted target root.
  Fallback: if no squashfs image is present, `rsync` copies the running live
  root with exclusions for virtual filesystems, live mounts, boot/EFI, fstab,
  machine-id, hostname/hosts/resolv.conf and live history; this path logs that
  medium integrity could not be checked.
- Required directories (`/proc`, `/sys`, `/dev`, `/run`, `/tmp` mode 1777,
  `/boot/efi`, `/home`, `/root` 0700, `/var/tmp` 1777, etc.) are ensured and
  the extracted root is checked for `/etc/os-release` and `/bin/sh`.

### 2.6 System configuration

- User: `useradd` (with full name, home, bash shell, `sudo` group) and
  `chpasswd` via stdin; validated username/hostname/password rules.
- Hostname (`/etc/hostname`, `/etc/hosts`), locale (`/etc/locale.gen`,
  `locale-gen`), keyboard (`/etc/default/keyboard`), timezone
  (`/etc/localtime` symlink + `/etc/timezone`), `/etc/fstab` from resolved
  partitions (UUIDs; swap entry), and optional persistence of live
  NetworkManager connection profiles into the target when present.

### 2.7 Bootloader

- `/etc/default/grub` sets `GRUB_DISABLE_OS_PROBER=false` (and
  `GRUB_DISABLE_RECOVERY=false`), plus the KACS theme path when
  `/usr/share/kacs/grub` was copied into the target
  (`/boot/grub/kacs-theme/`). `update-initramfs -u -k all` runs in the chroot,
  then `grub-mkconfig -o /boot/grub/grub.cfg` with os-prober enabled so
  existing Windows/Linux installations appear in the GRUB menu.
- **UEFI:** chroot `grub-install --target=x86_64-efi --efi-directory=/boot/efi
  --bootloader-id=KACS --recheck`; verifies `EFI/KACS/grubx64.efi`; verifies a
  KACS NVRAM boot entry with `efibootmgr -v` and creates it with `efibootmgr -c`
  if missing. If no NVRAM entry can be created/verified, installation fails
  with an actionable error (firmware may not expose writable EFI variables).
  Removable fallback `EFI/BOOT/BOOTX64.EFI` is installed **only** when
  `EFI/BOOT` is absent/empty; an existing fallback directory (for example a
  Windows fallback) is preserved and reported.
- **BIOS:** chroot `grub-install --target=i386-pc --recheck <disk>`; a GPT disk
  needs the BIOS Boot partition, an MBR disk needs the post-MBR gap. The
  installer does not assume UEFI and selects the path from detected firmware.

### 2.8 Verification

Post-install checks (`verify.py`) run before success is reported: target
root/fstab consistency, user account exists in the target, ESP/GRUB files
present for UEFI, `grub.cfg` generated and non-empty, KACS theme when
installed, kernel/initrd present, and existing OS partitions still carry their
original UUIDs/partition table entries for dual-boot plans. Failures mark the
install as failed and are shown on the Complete/Progress UI and in the log.

## 3. Safety model

| Risk | Control |
|---|---|
| Accidental erase | Mode selection + destructive >= size warnings + Summary confirmation phrase + `ExecutionPermit` bound to the exact plan digest |
| Installing onto the running live USB | Live source disk/partition detected; refused in planning, validation, engine and planner UI |
| Overwriting an existing OS/ESP | Existing partitions default to PRESERVE; dual-boot only touches unallocated space; manual format/delete of OS or populated ESP requires explicit overwrite confirmation (`allow_os_overwrite`) |
| Changing partition tables unexpectedly | Existing GPT/MBR layout preserved; dual-boot requires free space and never resizes |
| Partial failure | Mounts are always cleaned up in `finally`; errors include stage; cancellation at safe boundaries; pre-write failures leave disks untouched |
| Secret leakage | Passwords accepted only via GUI entry/stdin, passed via stdin to `chpasswd`, registered with logger redaction; config JSON includes no password by default |
| EFI fallback clobbering | `EFI/BOOT/BOOTX64.EFI` written only if `EFI/BOOT` is absent or empty |
| Disk space exhaustion | Minimum root 8 GiB, ESP 256 MiB, swap 0 or ≥256 MiB, home ≥1 GiB validated against free space before writes |
| Medium tampering | Squashfs SHA-256 verified against medium manifest before extraction |

The confirmation phrase format is `"{VERB} {disk-name} {sha256(canonical public config)[:4]}"`
where VERB is `ERASE`, `INSTALL USB`, `APPLY PLAN`, or `DUAL BOOT`.

## 4. ISO and boot-menu integration

- Boot menu (GRUB UEFI and Syslinux BIOS) adds **Install KACS OS (graphical
  installer)** with `kacs.installer=1`; the default live entry is unchanged
  and does not start the installer.
- `kacs-installer.service` (systemd) has
  `ConditionKernelCommandLine=kacs.installer=1`, runs
  `/usr/local/bin/kacs-installer-autostart` on VT1 (`xinit ... --fullscreen`
  via `Xwrapper.config`), conflicting only with `getty@tty1`.
- Launchers: `/usr/local/bin/kacs-installer` (CLI), `/usr/local/bin/kacs-installer-gui`
  (GTK wizard), `/usr/local/bin/kacs-installer-autostart` (boot entry).
- Package list `kacs-installer.list.chroot`: minimal Xorg (core, legacy,
  vesa/fbdev/intel, libinput), GTK3/PyGObject, fonts, dbus-x11, rsync,
  squashfs-tools, grub-common/grub2-common/grub-efi-amd64-bin/grub-pc-bin,
  os-prober, efibootmgr, mtools, passwd. `python3-gi-cairo` is included for
  GTK/Cairo integration.
- The KACS GRUB theme and background are copied to `/usr/share/kacs/grub` for
  the installed system; original assets remain untouched.

## 5. Supported configurations

| Configuration | Support status |
|---|---|
| UEFI + GPT clean install (erase disk), HDD/SATA SSD/NVMe/USB | Implemented; UEFI VM clean install and first boot tested; SATA/NVMe/USB device classes covered by loop/unit tests |
| BIOS + MBR/GPT clean install | Implemented; BIOS VM clean install and first boot tested |
| Dual boot with existing Linux (unallocated space) | Implemented; loop-device integration test preserves ESP/Linux UUIDs and data; VM dual-boot plan/bootloader test recorded below |
| Dual boot with existing Windows (unallocated space, existing ESP reused) | Implemented and unit/loop-tested for partition preservation; real Windows installation and os-prober Windows entry verified only to the extent recorded below |
| Manual partitioning (existing/new partitions, reuse/format/delete with confirmation) | Implemented; state/planning unit tests and loop-device BIOS reuse test |
| Install to separate USB target | Implemented; refused when target is the running live USB (loop test); no physical USB test |
| Separate-disk dual boot | Implemented in planning/engine (existing OS on another disk); unit-tested |

## 6. Failure and recovery strategy

- Failures before `partition` (validation, discovery, authorization) leave all
  disks untouched.
- Partitioning is not cancellable once started; later stages cancel at the
  next command boundary. Any failure or cancellation triggers unmount of bind
  mounts and target mounts and logs the failing stage.
- The install log is `/var/log/kacs-installer.log` (redacted); the CLI
  fallback is `/tmp/kacs-installer.log` if `/var/log` is not writable.
- Bootloader failure (for example no writable NVRAM) leaves the target
  mounted state cleaned up and reports the exact remediation (firmware boot
  menu selection / manual `efibootmgr`). Re-running the installer or repairing
  GRUB from the live session is possible; no automatic rollback of partitions
  is attempted.
- Verification failures are reported with per-check pass/fail; the installed
  system may still be repairable but is not marked successful.

## 7. Executed test evidence

> VM results are recorded in [ISO_BUILD.md](ISO_BUILD.md) and ignored
> `build/output/installer-vm-*`. Only executed evidence is claimed.

### 7.1 Host unit tests (Windows, Python 3.12)

- `python -m unittest tests.test_installer_model_planning -v` — 42 tests, OK.
- `python -m unittest tests.test_installer_backend -v` — 63 tests total in
  planning+backend? (see `CHANGELOG.md` for the final combined run).
- `python -m unittest tests.test_installer_ui_state -v` — 22 tests, OK.
- Full repository suite `python -m unittest discover -s tests -v` — see
  `PROJECT_STATUS.md` for the final count after all docs/edits.

### 7.2 Linux loop-device integration test (WSL2 Kali, real kernel loop devices)

`scripts/installer_loop_test.py` runs the real partitioner/mkfs/mount/base/user/
bootloader/verify engine against loop devices with a guarded executor that
refuses any non-loop device. Cases:

1. `erase_uefi`: GPT, ESP (vfat) + root (ext4) + swap; GRUB-tree stub and
   post-install checks.
2. `dual_boot_preserve`: existing ESP and Linux partition UUIDs and data
   bytes preserved; new root/swap created only in unallocated space.
3. `manual_bios_reuse`: MBR root/swap reuse without formatting; UUIDs unchanged.
4. `live_source_refusal`: targeting the live source raises `SafetyError` and
   leaves the partition table unchanged.

Result: all 4 cases passed (see `CHANGELOG.md` for the exact run date/output).

### 7.3 GTK wizard checks (WSL2 Kali, WSLg X11)

- `python3 -m kacs_installer.ui --self-test` under Xvfb / WSLg: prints
  `KACS_GUI_READY` and `KACS_GUI_SELFTEST_OK`.
- Fixture-driven walkthrough with synthetic disks/OSes captured screenshots of
  Welcome, Installation Type, Storage Device, Partition Configuration
  (dual-boot, manual reuse, overwrite warning), User Account, System
  Configuration and Summary; verified the confirmation phrase gates the
  Install button and that an overwrite plan is blocked without confirmation.

### 7.4 Virtual-machine tests

See [ISO_BUILD.md](ISO_BUILD.md) for the STEP 04 ISO checksum and the
executed UEFI/BIOS live, installer-entry, clean-install and first-boot VM
results, including anything that could not be verified.

## 8. Known limitations / not verified

- **Secure Boot unsupported** (unsigned stock Kali kernel, OQ-004).
- **No automatic resizing** of existing partitions; dual-boot requires free
  unallocated space on the target disk.
- **No disk encryption (LUKS), LVM, btrfs/ZFS, RAID, or encrypted /home**.
- **No network package installation**; base is the verified live image.
- **No Windows/Linux real OS dual-boot tested in VM** unless explicitly
  recorded in `ISO_BUILD.md`; dual-boot preservation is verified with synthetic
  OS markers and loop/VMs.
- **Physical hardware not validated** (OQ-013): no physical USB/HDD/SSD/NVMe
  install, no real firmware NVRAM quirks beyond OVMF.
- **No physical USB "install to USB" test**; live USB refusal tested via loop
  and planning.
- **No 32 GB USB install test**; ADR-018 sizing constraints remain.
- **GTK wizard interaction** in VM is limited to service start/screenshot if
  Xorg/GTK runs in QEMU; full click-through is fixture-tested on WSLg. See
  `ISO_BUILD.md` for what was actually observed.
- **BIOS test** uses QEMU SeaBIOS; physical legacy BIOS and CSM behavior on
  modern firmware is unverified.
- The confirmation phrase is a safety gate for humans, not a cryptographic
  signature; the CLI must be run as root from the live session.
- Logging redaction covers registered secrets; users should still review logs
  before sharing.

## 9. Reproduction

```bash
# Host unit tests (Windows or Linux)
python -m unittest tests.test_installer_model_planning tests.test_installer_backend tests.test_installer_ui_state -v

# Loop-device integration test (WSL2 Kali as root)
python3 "/mnt/d/KACS OS/scripts/installer_loop_test.py"

# GUI smoke test (WSL2 Kali with a display, e.g. WSLg or Xvfb)
PYTHONPATH="/mnt/d/KACS OS/installer" python3 -m kacs_installer.ui --self-test

# VM live check and clean install (WSL2 Kali with QEMU/KVM + OVMF)
python3 "/mnt/d/KACS OS/scripts/installer_vm_test.py" --help
```

## 10. History

- **STEP 02:** installer not implemented; Debian Installer stage disabled; no
  install menu entry existed.
- **STEP 03:** read-only `storage/kacs_storage/installer_readiness.py`
  discovery only; no destructive operations.
- **STEP 04:** this implementation, menu entry, ISO integration and test
  evidence.
