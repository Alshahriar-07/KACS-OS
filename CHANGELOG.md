# Changelog

All notable project changes are recorded here in reverse chronological order. This root file is canonical; `PROJECT DOCS/17_PROJECT_TRACKING/CHANGELOG.md` is a compatibility pointer.

## 2026-12-31 — STEP 04 + XFCE desktop foundation (ISO built and QEMU-tested)

### Implemented / changed

- Added `os/live-build/kali-config/variant-kacs/package-lists/kacs-desktop.list.chroot` for an unbranded Kali XFCE desktop foundation: `kali-linux-core`, `kali-desktop-live`, `kali-desktop-xfce`, plus explicit integration packages required because live-build sets `APT::Install-Recommends=false` (`gvfs-backends`, `gvfs-fuse`, `thunar-volman`, `tumbler`, `udisks2`, `xdg-user-dirs`, `libgl1-mesa-dri`). `kali-linux-default` and the Kali tool catalog were not added.
- Updated `hardware-support.list.chroot` with `kali-linux-firmware-graphics`, `xserver-xorg-input-all`, `xserver-xorg-video-all`.
- Updated `zz-kacs-branding.chroot` to verify XFCE/LightDM files, restore `Theme=kacs` after `kali-themes`, enable LightDM and NetworkManager, write updated `/etc/kacs-release`, and rebuild initramfs.
- Added LightDM systemd drop-ins under both `includes.chroot/etc/systemd/system/lightdm.service.d/10-kacs-installer.conf` and `display-manager.service.d/10-kacs-installer.conf` with `ConditionKernelCommandLine=!kacs.installer=1` so the Install entry keeps VT1 for the KACS installer X session.
- Updated `includes.chroot/etc/issue`, `os/live-build/build-kacs.sh` (default `KACS_VERSION=2026.4-step04-xfce`, unmodified wallpapers copied to `/usr/share/kacs/assets/wallpapers/`, updated BUILD_INFO wording), and corrected asset-directory references in `UI OD.md` to `Assest/`.
- Added `scripts/desktop_vm_test.py`: QEMU/KVM + OVMF harness that verifies LightDM/XFCE session processes, Thunar, qterminal, NetworkManager applet/editor, XFCE settings, notifications, screenshots, graphical logout to LightDM and graphical re-login.
- Updated `PROJECT DOCS/02_OS_CORE/{ISO_BUILD,LIVE_BUILD,BOOT_SYSTEM}.md`, `PROJECT DOCS/15_TESTING/TEST_STRATEGY.md`, `PROJECT_STATUS.md`, `TRACE.md`, `PROJECT_BRAIN.md`, `OPEN_QUESTIONS.md`, `README.md` and this changelog with the XFCE foundation build/VM evidence; no KACS visual rebranding was started.

### Build result

- Built `kali-linux-2026.4-step04-xfce-live-kacs-amd64.iso` (2,365,763,584 bytes; SHA-256 `a08a3f81465e5a567b591f69678401ea71c796a7c399256036fe92e62d35f77c`; SHA-512 `e1d5dc8676456973eb823f29bf610d0e7dd5c01ed51995c5a5735a33abbb5c34643500f148be50548639136746e28f0c9bdc8ac0bb67d25e20ad2599b77f6788`).
- Manifest: `package-manifest-2026.4-step04-xfce.tsv` (1,442 packages; STEP 02 base had 458), `linux-image-amd64 7.2.15-1kali1`; artifacts/checksums/logs/config snapshot in ignored `build/output/`.
- Build recovery note: the initial build was interrupted after the chroot/hook stage; resumed using the existing chroot, installed the skipped kernel package manually, and rebuilt the full binary stage with `lb binary`. Recorded in `build/output/BUILD_INFO.txt` and the preserved logs.
- Asset hashes under `Assest/` matched before/after; repository assets unchanged. Wallpaper originals are staged in the ISO but not applied.

### Validation (executed 2026-12-31)

- `scripts/desktop_vm_test.py` with QEMU/KVM + OVMF UEFI (Secure Boot disabled, 3 GB RAM, 2 vCPUs): PASS — serial login, LightDM active/enabled, XFCE session/panel/desktop, Whisker menu, Thunar, qterminal, NetworkManager controls, system settings, notifications, graphical logout/greeter, graphical re-login as `kali`, clean QEMU shutdown (`rc=0`). Evidence and screenshots in ignored `build/output/vm-desktop-xfce/`.
- `python -m py_compile scripts/desktop_vm_test.py` → OK; `bash -n` syntax checks for the hook/build wrapper passed in the WSL build environment.
- `python -m unittest tests.test_repository_integrity -v` → 14 tests, OK.
- `python scripts/validate_repo.py` → 9 checks, 0 failures, 0 warnings after corrections in this change.
- **Not executed / unavailable:** VMware boot (VMware not installed on host), physical hardware/USB, persistence boot, graphical GRUB/Plymouth splash capture, combined Install-entry boot with LightDM drop-ins, full KACS desktop rebranding/custom shell, AI runtime/models.

## 2026-12-30 — STEP 03: USB & Storage Management System (implemented on host; boot/hardware verification blocked)

**No ISO was built or modified in STEP 03 (explicit user instruction: DO NOT BUILD ANY ISO).**

### Implemented

- Added Python 3 standard-library storage subsystem `storage/kacs_storage/` with injectable command/probe backends, service facade, terminal UI and CLI (`python -m storage.kacs_storage ...`).
- Added storage detection/classification (`detection.py`): live USB temporary/persistent, live medium, installed OS disk, host/internal storage, external storage; running live medium detection/protection; free-space reporting; device/partition/mount-policy state.
- Added live persistence support (`persistence.py`, `boot/persistence/`): `persistence.conf` parser/validator/renderer, selective default critical paths (user prefs, NetworkManager, OpenVPN, WireGuard, SSH, `/etc/kacs`), ext4 label `persistence` validation, `crypto_LUKS` locked detection, and fail-safe fallback to temporary live mode when requested persistence is missing/locked/invalid.
- Added configurable 20 GB OS + 8 GB persistence layout validation (`config.py`) with real-capacity checks, environment overrides, ADR-018 rejection on nominal 32 GB USB, and `capacity-check` CLI.
- Added controlled host access and workspace management (`host_access.py`, `fs_safety.py`): default USB Only Mode, explicit `safe_read` (read-only host mounts) and `workspace` permissions persisted in a local state file, exact workspace phrase `ENABLE KACS WORKSPACE`, separate confirmed creation of `KACS/{Applications,Models,Projects,Cache,Downloads,UserData}`, NTFS hibernation/dirty/unknown fail-closed logic via `ntfsinfo`, filesystem compatibility matrix, path traversal and symlink-escape rejection, preflight before directory creation.
- Added controlled operations (`operations.py`): mount with policy options (mountpoint must already exist), unmount, safe removal (`umount` + `sync`), eject, read-only `fsck -n`, SMART health parsing (`smartctl -H -j`); destructive operations are blocked by `DestructiveOperationGuard` and no destructive command exists.
- Added read-only installer-readiness discovery (`installer_readiness.py`) for STEP 04: partitions, existing OS evidence, filesystem reuse/reformat flags, bootloader mode, running live medium/system disk protection; no installer actions implemented.
- Added terminal storage UI (`ui.py`, `cli.py`): status, devices, persistence, permissions, mount plan/mount/unmount, host-access, workspace creation, safe removal, eject, fsck, health, capacity check, install targets; text and JSON output; explicit `--confirm` for mutations; logging via `kacs.storage`.
- Added 42 host unit tests in `tests/storage_step03/` using fake command runners and temporary directories; updated `tests/test_repository_integrity.py` to allow the implemented `storage/` domain.
- Updated documentation: this changelog, `TRACE.md`, `PROJECT_BRAIN.md`, `PROJECT_STATUS.md`, `OPEN_QUESTIONS.md`, storage specifications, architecture/repository structure, hardware/testing docs, and STEP 02 `ISO_BUILD.md` placeholders (honestly marked VM test not recorded).

### Created / modified files (STEP 03)

- Created: `storage/__init__.py`; `storage/kacs_storage/{__init__,__main__,models,safety,runner,config,persistence,fs_safety,host_access,detection,operations,installer_readiness,service,ui,cli}.py`; `boot/persistence/{README.md,persistence.conf.example}`; `tests/storage_step03/{__init__,support,test_detection_and_modes,test_host_workspace_safety}.py`.
- Modified: `tests/test_repository_integrity.py`, `CHANGELOG.md`, `TRACE.md`, `PROJECT_BRAIN.md`, `PROJECT_STATUS.md`, `OPEN_QUESTIONS.md`, `PROJECT DOCS/01_ARCHITECTURE/{STORAGE_ARCHITECTURE,REPOSITORY_STRUCTURE}.md`, `PROJECT DOCS/02_OS_CORE/{FILESYSTEM_AND_PERSISTENCE,ISO_BUILD}.md`, `PROJECT DOCS/07_SYSTEM_SERVICES/HARDWARE_STORAGE_NETWORK_SERVICES.md`, `PROJECT DOCS/08_SECURITY/STORAGE_PRIVACY_AND_AUDIT.md`, `PROJECT DOCS/12_STORAGE/{HOST_WORKSPACE,USB_CAPACITY_AND_LAYOUT}.md`, `PROJECT DOCS/13_HARDWARE/HARDWARE_REQUIREMENTS.md`, `PROJECT DOCS/15_TESTING/TEST_STRATEGY.md`.

### Validation (executed 2026-12-30)

- `python -m unittest discover -s tests/storage_step03 -t . -v` → 42 tests run, OK (1 skipped: symlink creation requires privilege on Windows).
- `python -m unittest discover -s tests -v` → latest run in the workspace: 119 tests run, OK (1 skipped). STEP 03 contributes the 42 storage tests; other tests present in the workspace also passed (the full-suite count varies as unrelated workspace files change).
- `python scripts/validate_repo.py` → 9 checks, 0 failures, 7 warnings in the latest run; the warnings were lowercase asset-path references in a separately added `UI OD.md` (not created or edited by STEP 03). STEP 03 docs introduced no validator failures.
- No ISO build, VM boot, physical USB, or installer execution was performed.

### Known limitations / blocked verification

- No ISO built per instruction; storage code/templates are not integrated into the bootable image, and actual live USB (temporary/persistent), reboot persistence recovery, encrypted persistence unlock, full installation, USB hot-unplug, NTFS hibernation, SMART, fsck and mount commands were not executed on Linux/real hardware.
- No desktop UI exists yet; storage UI is terminal/JSON only.
- Workspace write confinement is enforced at the API level only; kernel-level enforcement remains OQ-007. Symlink-escape unit test skipped on Windows due to symlink privilege.
- STEP 04 installer not started; only read-only target discovery is provided.

## 2026-12-29 — STEP 01: Repository audit and engineering foundation (completed)

### Documentation integration

- Established the canonical documentation hierarchy (ADR-019): root context files are authoritative, `PROJECT DOCS/` holds detailed subsystem specifications, and `PLAN/` is preserved as a frozen legacy archive.
- Added canonical root `PROJECT_STATUS.md`, `CHANGELOG.md`, and `TRACE.md`; updated `PROJECT_BRAIN.md`, `IMPORTANT_DECISIONS.md`, `OPEN_QUESTIONS.md`, `AI_AGENT_WORK_PROTOCOL.md`, and `README.md`.
- Converted duplicated pre-STEP-01 context files under `PROJECT DOCS/00_PROJECT_CONTEXT/` and tracking copies under `PROJECT DOCS/17_PROJECT_TRACKING/` into clearly marked compatibility pointers to the root canonical documents.
- Updated `PROJECT DOCS/DOCUMENT_INDEX.md` to index the active documents including `ARCHITECTURE_VALIDATION.md`.

### Decisions and conflicts

- Renumbered/reconciled ADR identifiers to ADR-001..ADR-020 (16 product decisions, 4 engineering/governance decisions) with a legacy ADR migration map in `DECISION_LOG.md`; legacy `PLAN/` decisions are preserved.
- Reconciled the KOS-001..KOS-014 conflict between `FEATURE_MATRIX.md` and the old TRACE table in root `TRACE.md`, added legacy ID migration mapping, and added KOS-015 for the old "Research project workflow" row.
- Corrected the active-document asset directory spelling to the actual `Assest/` path (case-sensitive); `PLAN/` historical files are untouched.
- Corrected the missing `mark.png` reference in the active design specification; no artwork was generated.
- Recorded the asset-count discrepancy: the brief expected 11 files, the repository contains 10; tracked as OQ-022. No file was invented.

### Assets

- Replaced the incomplete asset manifest with a full manifest for all 10 existing `Assest/` files: exact filename, format, dimensions, byte size, SHA-256, intended usage, and validation status.
- Created `tests/fixtures/asset_manifest.json` as the machine-readable baseline. Original asset bytes are unchanged.

### Architecture validation

- Extended `PROJECT DOCS/01_ARCHITECTURE/ARCHITECTURE_VALIDATION.md` with explicit CONFIRMED / PROPOSED / UNRESOLVED classifications covering Live Build feasibility, Secure Boot limitation, Tauri/WebKitGTK dependencies, XFCE/shell integration, installer choice, dual-boot safety, Qwen3.5 artifact compatibility/pinning, llama.cpp compatibility, ISO storage constraints, and USB sizing. Upstream research findings remain findings, not implementation claims.

### Engineering foundation

- Added `.gitignore` (models, partial downloads, secrets, OS images, caches), `.gitattributes`, `.editorconfig`.
- Added `scripts/validate_repo.py` (Python standard library only) covering all nine requested repository checks.
- Added `tests/test_repository_integrity.py` (Python standard library only).
- No application modules, fake implementation directories, desktop code, AI runtime, installer, or ISO were created.

### Validation (executed 2026-12-29)

- `python scripts/validate_repo.py` → exit code 0; 9 checks, 0 failures, 0 warnings. Checks: required context files, 16 product decisions/ADR register, 137 relative Markdown links, asset existence/manifest, 10 asset hashes/sizes/formats/dimensions, ADR consistency, 15 requirement IDs, duplicate documentation (7 pointers), missing/broken references (22 OQ IDs).
- `python -m unittest discover -s tests -v` → exit code 0; 14 tests ran, all `ok`.
- `git diff --exit-code -- Assest` → exit code 0; all original asset bytes unchanged from the pre-STEP-01 baseline commit.

### Git

- Repository is on `main`. Pre-STEP-01 baseline commit `9026e55` was retained. The local `AI MODELS/` directory (local GGUF model files and a local README) remains untracked and ignored; no model binaries, secrets, credentials, or ISO files were committed.

## Earlier baseline (pre-STEP-01 archive)

- Initial planning baseline was created from the KACS OS planning requirements: central documentation set, legacy lowercase asset-folder paths, multi-agent work protocol, and the external model-training boundary. These historical statements are preserved in `PLAN/` and earlier commits. Do not silently hide previous decisions.
