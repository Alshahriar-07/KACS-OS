# Project Status

> Canonical status register. Last updated: 2026-12-31 (STEP 04 + XFCE desktop foundation).
> Only reproducible evidence upgrades a status. Documentation alone does not prove implementation.

## Overall status

**STEP 04 + XFCE DESKTOP FOUNDATION PROTOTYPE ISO BUILT AND QEMU/KVM UEFI BOOT-TESTED.** STEP 01 established the documentation and repository baseline. STEP 02 produced the Kali Live Build pipeline and a prototype live ISO. STEP 03 added the host-tested USB/storage library and persistence templates. STEP 04 added the custom modular installer prototype (Python backend + GTK3 wizard) and its **Install KACS OS** boot entry. The latest `2026.4-step04-xfce` build adds the **unbranded Kali XFCE desktop foundation** (LightDM, XFCE session, Thunar, qterminal, NetworkManager applet, notifications, settings) on the default live entry. The ISO was boot-tested in QEMU/KVM with UEFI; **VMware was not available**, and physical hardware, persistence boot, combined Install-entry re-test, full KACS desktop rebranding/custom shell, AI runtime and models remain unverified or unimplemented.

## Subsystem status

| Subsystem | Status | Present evidence | Required to advance |
|---|---|---|---|
| Canonical documentation | BASELINE ESTABLISHED | Root canonical documents and `PROJECT DOCS/` index exist; XFCE build/VM evidence recorded in `ISO_BUILD.md`, `LIVE_BUILD.md`, `BOOT_SYSTEM.md` | Keep docs synchronized with executed evidence |
| Repository integrity tooling | IMPLEMENTED (offline checks) | `scripts/validate_repo.py`, `tests/test_repository_integrity.py`, `tests/fixtures/asset_manifest.json` | Run on every repository change |
| Assets | BASELINE RECORDED | 10 files under `Assest/` with dimensions, sizes, SHA-256 hashes, usage, and validation status in `ASSET_MANIFEST.md`; build hash-check unchanged; wallpapers staged unmodified in ISO | Resolve asset licensing (OQ-018) and 10-vs-11 count question (OQ-022) |
| Product requirements | PLANNED | `PROJECT DOCS/00_PROJECT_CONTEXT/PRODUCT_REQUIREMENTS.md`, `TRACE.md` | Approved, testable acceptance criteria and owners |
| Kali Live Build | IMPLEMENTED (prototype ISO built and VM boot-tested) | `os/live-build/build-kacs.sh` + config; `2026.4-step04-xfce` ISO, checksums, logs, manifest (1,442 packages), config snapshot in ignored `build/output/`; QEMU/KVM UEFI desktop test passed | Reproducible clean build, physical USB test, installer-entry re-test, release signing (OQ-001, OQ-015) |
| Boot / persistence | PARTIAL (live desktop boot tested; persistence boot blocked) | STEP 02 GRUB/Plymouth/Syslinux configs; STEP 03 `storage/kacs_storage/` + `boot/persistence/` templates; live UEFI boot into LightDM/XFCE with serial console and shutdown verified; LightDM drop-ins preserve Install entry VT1 | ISO boot with persistence, reboot recovery, encrypted persistence, failure tests (OQ-003); re-test Install entry with LightDM drop-ins |
| Installer / dual boot | PARTIAL (prototype implemented; not re-tested in XFCE ISO run) | STEP 04 `installer/kacs_installer/` backend + GTK3 wizard, launchers/systemd unit, boot entry; docs/tests in `INSTALLER_AND_DUAL_BOOT.md`; included in `2026.4-step04-xfce` ISO | Re-run Install entry VM test on the XFCE ISO; physical/real dual-boot validation (OQ-002) |
| Desktop shell | PARTIAL (XFCE foundation VM-tested; KACS rebranding/custom shell not started) | `kacs-desktop.list.chroot`; LightDM/XFCE session, panel, Whisker menu, Thunar, qterminal, Network Manager applet, settings and notification verified in QEMU with screenshots; logout/re-login verified | KACS visual rebranding using approved assets; custom shell integration (OQ-006); physical hardware/VMware validation |
| AI runtime | PLANNED | Architecture only; no code | Tool, permission, cancellation, and recovery tests (OQ-008, OQ-009) |
| Model artifacts | RESEARCH | Upstream model cards reviewed only; no artifact approved | Pinned revision, provenance, license, runtime compatibility, benchmarks (OQ-010 to OQ-012) |
| Storage management (USB/host) | PARTIAL (host tests) | `storage/kacs_storage/` library + terminal/CLI UI; 42 tests in `tests/storage_step03/` (41 passed, 1 skipped); no daemon; not installed in ISO | Real Linux probes/mounts/SMART/fsck, physical USB hot-unplug, GUI integration, ISO integration |
| Host workspace | PARTIAL (API policy tested) | `host_access.py`, `fs_safety.py`; USB Only default, explicit safe-read/workspace, NTFS fail-closed, `KACS/{Applications,Models,Projects,Cache,Downloads,UserData}`, path-escape tests | Kernel-level write confinement proof (OQ-007), real NTFS/host mount tests, Linux symlink test |
| Package Center | PLANNED | Policy only | Validated package metadata and install tests (OQ-014) |
| Security workspace | PLANNED | Design only | Scope, evidence, and report tests |
| Release ISO | PROTOTYPE BUILT (unbranded XFCE foundation; no release sign-off) | `kali-linux-2026.4-step04-xfce-live-kacs-amd64.iso` in ignored `build/output/`; QEMU/KVM UEFI desktop VM passed all desktop checks | Signed checksums, release validation, physical hardware, VMware check, branding and combined installer/desktop test |

## Latest verification (2026-12-31, STEP 04 + XFCE desktop foundation)

- **Build:** `bash "/mnt/d/KACS OS/os/live-build/build-kacs.sh"` produced `kali-linux-2026.4-step04-xfce-live-kacs-amd64.iso`:
  - size `2,365,763,584` bytes
  - SHA-256 `a08a3f81465e5a567b591f69678401ea71c796a7c399256036fe92e62d35f77c`
  - SHA-512 `e1d5dc8676456973eb823f29bf610d0e7dd5c01ed51995c5a5735a33abbb5c34643500f148be50548639136746e28f0c9bdc8ac0bb67d25e20ad2599b77f6788`
  - manifest: `package-manifest-2026.4-step04-xfce.tsv` (1,442 packages)
  - kernel: `linux-image-amd64 7.2.15-1kali1`; assets hash-check unchanged.
- **Build recovery:** initial build was interrupted after the chroot/hook stage; resumed from the existing chroot, installed the skipped kernel package manually, and rebuilt the full binary stage with `lb binary`. This is recorded in `build/output/BUILD_INFO.txt` and the build log.
- **VM test:** `scripts/desktop_vm_test.py` with QEMU/KVM + OVMF (Secure Boot disabled, 3 GB RAM, 2 vCPUs) passed: serial login, LightDM active/enabled, XFCE session processes, desktop/panel, Whisker menu, Thunar, qterminal, NetworkManager controls, system settings, notifications, graphical logout to LightDM greeter, graphical re-login as `kali`, and clean poweroff. Evidence and screenshots are in ignored `build/output/vm-desktop-xfce/`.
- **Not verified / not done:** VMware boot (VMware not installed); physical USB or hardware; graphical GRUB/Plymouth splash capture; Install-entry boot with the new LightDM drop-ins; persistence boot; full KACS desktop rebranding or custom shell; AI runtime/model artifacts.
- **Repository checks:** `python scripts/validate_repo.py` → 9 checks, 0 failures, 0 warnings; `python -m unittest tests.test_repository_integrity -v` → 14 tests OK; `python -m py_compile scripts/desktop_vm_test.py` → OK.

## Historical STEP 03 additions (2026-12-30)

- **Storage subsystem source:** `storage/kacs_storage/` (Python 3 standard library only) — models, safety guards, command runner, config/layout validation, persistence validation, filesystem safety, host access/workspace, detection/classification, controlled operations, installer-readiness discovery, service facade, terminal UI, CLI, package entry points.
- **Persistence templates:** `boot/persistence/README.md`, `boot/persistence/persistence.conf.example` (not yet in an ISO).
- **Tests:** `tests/storage_step03/` (42 tests) using fake command runners and temporary directories; 41 passed, 1 skipped on Windows symlink privilege. STEP 03 contributed no ISO build or VM/physical boot test.
- **Original assets:** repository on `main`; original `Assest/` bytes hash-verified by repository tests. Local AI model binaries are ignored and not committed.
- **STEP 02 artifacts:** ignored `build/output/` retains the STEP 02 prototype ISO, checksums, logs, 458-package manifest, config snapshot, and historical `BUILD_INFO` data; STEP 02 VM boot test was not recorded.

## Validation (historical 2026-12-30 commands)

Commands run from repository root:

```text
python -m unittest discover -s tests/storage_step03 -t . -v
python -m unittest discover -s tests -v
python scripts/validate_repo.py
```

Historical STEP 03 results: storage tests 42 run, 41 passed, 1 skipped; full workspace suite 119 tests OK (1 skipped) at that time; repository validator 9 checks, 0 failures, 7 warnings (lowercase asset-path references in the separately added `UI OD.md`, since corrected).

## Known limitations / remaining verification

- Live USB temporary/persistent scenarios, persistence recovery after reboot, encrypted persistence unlock, full installation on HDD/SSD/USB, USB disconnection on real hardware, filesystem compatibility on real mounts, and destructive-operation protection against real disks are verified only at host unit-test level with injected fixtures/commands or not executed.
- No custom KACS desktop shell or KACS visual rebranding exists yet; the latest ISO provides an unbranded Kali XFCE foundation, and storage UI remains terminal/JSON only.
- Workspace write confinement is enforced at the API level, not kernel level (OQ-007); symlink test skipped on Windows.
- The STEP 04 installer prototype is included, but the combined XFCE ISO Install entry was not re-tested in the desktop run; no claim of combined desktop+installer pass is made.
- No AI runtime or approved model artifacts are included.
