# Requirements Traceability

> Canonical requirement traceability. Last updated: 2026-12-31 (STEP 04 + XFCE desktop foundation).
> This file supersedes the legacy `PROJECT DOCS/17_PROJECT_TRACKING/TRACE.md` and reconciles the KOS-001..KOS-014 conflict between `PLAN/PRODUCT/FEATURE_MATRIX.md` and the earlier TRACE table.

## Canonical requirements

Status values: `PLANNED`, `RESEARCH`, `PARTIAL`, or `IMPLEMENTED` (with evidence caveats). Latest evidence is the `2026.4-step04-xfce` ISO built with the STEP 04 installer prototype plus Kali XFCE desktop foundation and boot-tested in QEMU/KVM UEFI (see [ISO_BUILD.md](PROJECT%20DOCS/02_OS_CORE/ISO_BUILD.md)). STEP 03 storage tests use fake command runners/temporary directories on Windows unless stated. Physical hardware, persistence boot, VMware, combined Install-entry retest and real-hardware tests remain unverified.

| Requirement ID | Requirement | Specification | Implementation | Test | Status | ADRs / open questions |
|---|---|---|---|---|---|---|
| KOS-001 | Kali-based bootable USB | `PROJECT DOCS/02_OS_CORE/LIVE_BUILD.md` | `os/live-build/build-kacs.sh`; `2026.4-step04-xfce` ISO in ignored `build/output/`; STEP 03 live-medium detection in `storage/kacs_storage/detection.py` | `scripts/desktop_vm_test.py` QEMU/KVM UEFI boot verified (serial login, XFCE desktop, shutdown); physical USB not tested; VMware unavailable | PARTIAL (QEMU UEFI boot verified; physical USB untested) | ADR-001, ADR-002, ADR-003, OQ-001 |
| KOS-002 | Live/Persistent boot mode | `PROJECT DOCS/02_OS_CORE/FILESYSTEM_AND_PERSISTENCE.md` | `storage/kacs_storage/persistence.py`, `detection.py`, `config.py`; `boot/persistence/persistence.conf.example` | `tests/storage_step03/test_detection_and_modes.py` simulated mode/persistence/fallback tests pass; actual persistence boot/reboot/LUKS not executed | PARTIAL (logic tested; boot blocked) | ADR-002, ADR-018, OQ-003 |
| KOS-003 | Safe installer with dual-boot review | `PROJECT DOCS/02_OS_CORE/INSTALLER_AND_DUAL_BOOT.md` | STEP 04 `installer/kacs_installer/` backend + GTK3 wizard and Install boot entry included in `2026.4-step04-xfce` ISO; STEP 03 readiness discovery in `storage/kacs_storage/installer_readiness.py` | Installer tests documented in `INSTALLER_AND_DUAL_BOOT.md`; combined XFCE ISO Install entry not re-tested in desktop run; real dual-boot/physical hardware unverified | PARTIAL (prototype; combined entry retest needed) | ADR-003, ADR-004, OQ-002 |
| KOS-004 | Custom desktop shell | `PROJECT DOCS/03_DESKTOP/DESKTOP_SHELL.md` | Kali XFCE desktop foundation included via `kacs-desktop.list.chroot` and LightDM/XFCE config; custom KACS shell/rebranding not started | QEMU desktop test passed XFCE session/panel/menu/Thunar/qterminal/network/settings/notifications/logout/re-login; custom shell test TBD | PARTIAL (XFCE foundation VM-tested; custom shell PLANNED) | OQ-006 |
| KOS-005 | Local Lite/Pro model runtime | `PROJECT DOCS/05_AI_SYSTEM/MODEL_MANAGER_AND_INFERENCE.md` | None — not started | Model benchmark TBD | RESEARCH | ADR-010, ADR-011, ADR-012, OQ-010, OQ-011, OQ-012, OQ-021 |
| KOS-006 | Permissioned AI agent | `PROJECT DOCS/05_AI_SYSTEM/TOOL_PROTOCOL_AND_PERMISSIONS.md` | None — not started | Policy tests TBD | PLANNED | ADR-013, ADR-014, OQ-009 |
| KOS-007 | Scope manager | `PROJECT DOCS/10_RESEARCH_WORKSPACE/RESEARCH_WORKSPACE.md` | None — not started | Scope-enforcement test TBD | PLANNED | ADR-014, OQ-008 |
| KOS-008 | Activity/audit timeline | `PROJECT DOCS/05_AI_SYSTEM/MEMORY_AND_EVENTS.md` | None — not started | Event-schema and cancellation tests TBD | PLANNED | ADR-015, OQ-016 |
| KOS-009 | Package Center | `PROJECT DOCS/09_KALI_TOOLS/TOOL_CATALOG_POLICY.md` | None — not started | Catalog and install tests TBD | PLANNED | ADR-016, OQ-014 |
| KOS-010 | Host KACS workspace | `PROJECT DOCS/12_STORAGE/HOST_WORKSPACE.md` | `storage/kacs_storage/host_access.py`, `fs_safety.py`, `service.py`, `ui.py`, `cli.py` | Host read-only, permission phrase, NTFS fail-closed, workspace layout/path escape and CLI unit tests pass (symlink test skipped on Windows); real mount/kernel confinement not executed | PARTIAL (API policy tested; kernel confinement unverified) | ADR-005, ADR-006, OQ-007 |
| KOS-011 | Evidence and report manager | `PROJECT DOCS/10_RESEARCH_WORKSPACE/RESEARCH_WORKSPACE.md` | None — not started | Evidence/report workflow tests TBD | PLANNED | ADR-015, OQ-016 |
| KOS-012 | Hardware profiles | `PROJECT DOCS/13_HARDWARE/HARDWARE_REQUIREMENTS.md` | None — not started | Hardware matrix tests TBD | PLANNED | OQ-012, OQ-013 |
| KOS-013 | Backup/recovery | `PROJECT DOCS/02_OS_CORE/UPDATE_AND_RECOVERY.md` | None — not started | Recovery and rollback tests TBD | PLANNED | OQ-015 |
| KOS-014 | Optional Firefox | `PROJECT DOCS/11_APPLICATIONS/DEFAULT_APPLICATIONS.md` | None — not started | Browser configuration tests TBD | PLANNED | ADR-007, ADR-008, ADR-009 |
| KOS-015 | Research project workflow | `PROJECT DOCS/10_RESEARCH_WORKSPACE/RESEARCH_WORKSPACE.md` | None — not started | Workflow tests TBD | PLANNED | OQ-008 |

## Legacy requirement ID migration (STEP 01, 2026-12-29)

Before STEP 01, two documents assigned different meanings to the same `KOS-###` identifiers:

- `PLAN/PRODUCT/FEATURE_MATRIX.md` defined `KOS-001`..`KOS-014` (the complete feature matrix).
- `PROJECT DOCS/17_PROJECT_TRACKING/TRACE.md` defined only eight rows and reused `KOS-007` for "Host workspace confinement" and `KOS-008` for "Research project workflow", colliding with `FEATURE_MATRIX.md` (`KOS-007` = Scope manager, `KOS-008` = Activity/audit timeline).

Resolution: the canonical scheme uses `KOS-001`..`KOS-014` from `FEATURE_MATRIX.md`. The old TRACE row "Host workspace confinement" maps to `KOS-010` (Host KACS workspace, with confinement covered by ADR-006). The old TRACE row "Research project workflow" receives the new unique ID `KOS-015` so no identifier is reused with a different meaning.

| Legacy reference | Source | Canonical ID |
|---|---|---|
| KOS-001 — Kali-based bootable USB | `FEATURE_MATRIX.md` / old TRACE | KOS-001 |
| KOS-002 — Live/Persistent boot mode | `FEATURE_MATRIX.md` / old TRACE | KOS-002 |
| KOS-003 — Safe installer with dual-boot review | `FEATURE_MATRIX.md` / old TRACE | KOS-003 |
| KOS-004 — Custom desktop shell | `FEATURE_MATRIX.md` / old TRACE | KOS-004 |
| KOS-005 — Local Lite/Pro model runtime | `FEATURE_MATRIX.md` / old TRACE | KOS-005 |
| KOS-006 — Permissioned AI agent | `FEATURE_MATRIX.md` / old TRACE | KOS-006 |
| KOS-007 — Scope manager | `FEATURE_MATRIX.md` | KOS-007 |
| KOS-008 — Activity/audit timeline | `FEATURE_MATRIX.md` | KOS-008 |
| KOS-009 — Package Center | `FEATURE_MATRIX.md` | KOS-009 |
| KOS-010 — Host KACS workspace | `FEATURE_MATRIX.md` | KOS-010 |
| KOS-011 — Evidence and report manager | `FEATURE_MATRIX.md` | KOS-011 |
| KOS-012 — Hardware profiles | `FEATURE_MATRIX.md` | KOS-012 |
| KOS-013 — Backup/recovery | `FEATURE_MATRIX.md` | KOS-013 |
| KOS-014 — Optional Firefox | `FEATURE_MATRIX.md` | KOS-014 |
| Old TRACE KOS-007 — Host workspace confinement | Old `PROJECT DOCS/17_PROJECT_TRACKING/TRACE.md` | KOS-010 |
| Old TRACE KOS-008 — Research project workflow | Old `PROJECT DOCS/17_PROJECT_TRACKING/TRACE.md` | KOS-015 |

Frozen `PLAN/` files keep the legacy IDs for provenance. Going forward, use only the canonical IDs in this table. Do not renumber or reuse an ID.

## STEP 04 + XFCE desktop foundation evidence summary (2026-12-31)

- Built `kali-linux-2026.4-step04-xfce-live-kacs-amd64.iso` (2,365,763,584 bytes; SHA-256 `a08a3f81465e5a567b591f69678401ea71c796a7c399256036fe92e62d35f77c`); manifest 1,442 packages; kernel `linux-image-amd64 7.2.15-1kali1`; assets hash-check unchanged.
- Boot-tested with QEMU/KVM + OVMF: serial login, LightDM active/enabled, XFCE session/panel/desktop, Whisker menu, Thunar, qterminal, NetworkManager applet/editor, XFCE settings, notifications, logout to greeter, graphical re-login as `kali`, clean poweroff all passed; screenshots and logs in ignored `build/output/vm-desktop-xfce/`.
- Not verified: VMware (not installed), physical hardware, persistence boot, graphical Plymouth/GRUB visuals in this run, combined Install-entry boot with LightDM drop-ins, KACS visual rebranding/custom shell, AI runtime/models.

## STEP 03 evidence summary (2026-12-30)

- Implemented modules: `storage/kacs_storage/`; templates: `boot/persistence/`; tests: `tests/storage_step03/` (42 run, 41 passed, 1 skipped on Windows symlink privilege); repository validator: 9 checks, 0 failures, 7 warnings from separately added `UI OD.md` lowercase asset-path references (not STEP 03 files; since corrected).
- Scenario mapping: (1) live temporary, (2) live persistent, (3) simulated persistence recovery/fallback, (4) full install HDD/SSD detection, (5) full install USB detection, (6) host read-only policy, (7) workspace permission/layout, (8) disconnection command failure handling, (9) filesystem compatibility/NTFS fail-closed, (10) destructive-operation guards/confirmations — all verified only at host unit-test level with fake runners/temporary directories.
- Not executed: any ISO build or boot, VM boot, real USB/HDD/SSD probing, mount/unmount/eject/SMART/fsck commands, physical disconnection, reboot recovery, LUKS encryption, full installation, desktop UI.

## Trace rules

- Add a row for every approved requirement.
- Never mark implementation complete without a real code location and reproducible test evidence.
- Keep specification paths real and relative to the repository root.
