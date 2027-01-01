# Open Questions

> Register of unresolved product, architecture, and engineering questions. Do not invent answers. Each item needs an assigned owner and validation evidence before it can close. Last reviewed: 2026-12-31 (STEP 04 + XFCE desktop foundation).

## How to use this register

- An open question is not permission to guess. If work depends on an unresolved answer, stop at the decision boundary or implement only the reversible, non-committing part.
- Closing an item requires a dated resolution note with evidence and linked ADR/spec updates.
- New questions receive the next unused `OQ-###` identifier.

## Release-blocking and architecture questions

| ID | Priority | Question | Why it blocks / validation needed | Owner |
|---|---|---|---|---|
| OQ-001 | P0 | Which Kali snapshot/release is pinned for each build, and on what clean build environment? | **Partially answered by STEP 02:** `kali-live` commit `adb2e38941662f105b57134e0155ec468da294ad`, branch `kali-last-snapshot` (Release 2026-12-17 04:03:06 UTC), WSL2 Kali build VM and package manifest are recorded in `PROJECT DOCS/02_OS_CORE/KALI_BASELINE.md`. Still open: snapshot-refresh policy, bit-for-bit reproducibility, and an independent clean release builder. | TBD |
| OQ-002 | P0 | Which installer technology and integration path can deliver **Live/Persistent Use** and **Install KACS OS** from one KACS image while meeting ADR-004? | Upstream Kali builds Live images with `kali-live`/live-build and Installer images with `kali-installer`/simple-cdd/Debian Installer. KACS needs an install path inside a live image. Calamares vs another approach must be prototyped on disposable disks; no installer is selected. | TBD |
| OQ-003 | P0 | What exactly persists in Live Persistent mode, with what encryption, quotas, and failure behavior? | Kali's documented encrypted persistence overlays persistent changes on the root via `persistence.conf` (`/ union`). KACS needs a deliberate policy: selective vs full persistence, LUKS2 parameters, key/recovery, size limits, corruption handling, and fail-closed unlock behavior. | TBD |
| OQ-004 | P0 | Is Secure Boot support in initial-release scope? | Kali documentation states the stock kernel is not signed for Secure Boot and instructs users to disable it. Supporting Secure Boot requires a validated signed boot chain; otherwise KACS must state clearly that Secure Boot is unsupported/disabled. STEP 02 VM test uses OVMF with Secure Boot disabled and adds no signed boot chain. | TBD |
| OQ-005 | P1 | Which firmware/boot modes are supported: UEFI only, or UEFI plus legacy BIOS? | Determines GRUB build, ISO layout, and the test matrix. Do not claim legacy or Secure Boot support without tests. STEP 02 produces UEFI GRUB and BIOS Syslinux artifacts; VM test evidence for UEFI (and BIOS if run) is in `PROJECT DOCS/02_OS_CORE/ISO_BUILD.md`. Physical firmware and legacy scope remain open. | TBD |
| OQ-006 | P0 | How is the KACS shell integrated with an XFCE session, and which components are replaced vs configured? | Tauri is an application runtime, not a window manager, panel, or session. Panel/dock, window management, session startup, tray, lock screen, and accessibility ownership must be decided before desktop work. | TBD |
| OQ-007 | P0 | What mechanism enforces "host read-only by default, writes only inside `KACS/`", and which host filesystems are supported? | A filesystem is normally mounted read-only or read-write as a unit. A narrow mount namespace/service or mediated mount strategy must be designed and tested for traversal, symlink/reparse-point, NTFS/exFAT semantics, dirty/hibernated volumes, and fail-closed behavior. | TBD |
| OQ-008 | P0 | How is target scope enforced for arbitrary Kali CLI/network tools, not only typed tools? | Prompt rules are not enforcement. Options must be evaluated for deterministic tool allowlists, argument validation, network namespace/egress policy, DNS handling, and shared infrastructure/CNAME/IP/SNI edge cases. No option is selected yet. | TBD |
| OQ-009 | P0 | What is the privileged controller's IPC/authorization/approval design? | Must settle transport (D-Bus/Polkit, local socket, or combination), peer authentication, action schema/versioning, user identity mapping, exact-action approval binding, cancellation, rate limits, and replay protection. D-Bus, Polkit, and Rust are candidates only. | TBD |
| OQ-010 | P0 | What exact Lite/Pro model revisions and runtime artifacts will be used, and how are they produced/verified? | Qwen3.5-2B/4B official model repositories exist under Apache-2.0, but they are multimodal Transformers-format models. GGUF/quantized artifacts need recorded source revision, conversion/quantization provenance, hash, license/notice review, pinned llama.cpp commit, and benchmark/eval evidence. No artifact is approved. | TBD |
| OQ-011 | P0 | Are models bundled in the ISO, offered as a verified first-boot download, or both? What final USB capacity/layout follows from measurements? | Both models and persistence affect image size. ADR-018 rejects the 20 GB + 8 GB layout on a nominal 32 GB drive. Measure ISO, models, EFI/boot, filesystem overhead, updates, and free-space headroom before selecting media (64 GB is only a candidate). | TBD |
| OQ-012 | P0 | Is 8 GB RAM a valid minimum target for the intended experience, especially Pro + desktop + browser? | Model weights, KV cache/context, desktop, and browser compete for memory. A 4B-class model plus context on 8 GB is at best constrained and unverified. Decide whether 8 GB means Lite-only reduced context, or raise the practical baseline; benchmark before publishing requirements. | TBD |
| OQ-013 | P1 | What is the supported hardware test matrix (CPU/GPU, Wi-Fi, storage, audio, input, laptops/desktops)? | Kali base support does not prove KACS hardware compatibility. Need target devices, firmware coverage, fallback behavior, and a documented unsupported-device experience. | TBD |
| OQ-014 | P1 | Which Kali packages are preinstalled, which are optional, and which catalog names map to real packages? | The catalog lists research names, not validated package IDs. Validate against the pinned repository snapshot for package name, version, license, architecture, size, dependencies, and maintenance status. STEP 02 validates a minimal live preinstall profile and records its package manifest; optional tool catalog mapping remains open. | TBD |
| OQ-015 | P1 | What are the update, rollback, and recovery models for live, installed, desktop, runtime, and model artifacts? | Immutable-image updates and package updates need separate channels, signing/verification, atomicity/recovery, persistence compatibility, and user-data preservation. No update mechanism has been selected. | TBD |
| OQ-016 | P1 | How are SQLite state, audit logs, and evidence protected, retained, exported, and checked for tampering? | The agent must not be able to erase its own audit trail. Decide storage location, permissions, append-only/tamper-evident design, encryption at rest, rotation/retention, export/deletion, and crash consistency. | TBD |
| OQ-017 | P1 | Which credential vault/keyring integration holds API tokens and secrets? | Secrets must not live in plaintext config, SQLite, logs, or command history. Select a supported OS mechanism after the Kali base is fixed; avoid adding an unnecessary secret-store technology. | TBD |
| OQ-018 | P1 | What are the ownership/license/redistribution terms of the existing `Assest/` artwork? | No asset license file or provenance record exists. Confirm rights before distributing images or reusing artwork; the banner carries an author name. | TBD |
| OQ-019 | P2 | Should `banner.jpeg` wording and the missing `mark.png` reference be corrected? | The banner reads "KALI AGENTIC CYBER SYSTEM OS" while the product identity is "KALI AGENTIC CYBER SECURITY OS". `main Design system.md` referenced `mark.png`, which does not exist. Originals were preserved; decide whether to keep, derive approved variants, or replace. | TBD |
| OQ-020 | P1 | What license governs the KACS OS repository and what dependency/license policy applies? | **Partially answered by STEP 02:** root `LICENSE` now contains the owner-created Apache-2.0 text (preserved byte-for-byte when renamed from `LICENCE`). Still open: legal validation, allowed dependency/asset/model licenses, attribution/NOTICE handling, and SBOM expectations. | TBD |
| OQ-021 | P1 | What evaluation suite, thresholds, and target hardware define acceptable Lite/Pro quality and safety? | Model quality/safety claims need a held-out benchmark covering tool-call validity, scope/permission compliance, prompt-injection resistance, cancellation/recovery, latency, and RAM/VRAM. A benchmark score is not proof of safe autonomy. | TBD |
| OQ-022 | P1 | Why does the STEP 01 brief expect 11 existing asset files when `Assest/` contains 10 (8 JPEG, 1 PNG, 1 ICO)? | No 11th file exists anywhere in the workspace. The manifest documents the 10 actual files exactly and does not invent a missing file. Confirm whether an intended file (for example a missing mark image) was never supplied or whether the expected count was mistaken. | TBD |

## Partially answered by STEP 04 + XFCE desktop foundation (2026-12-31)

- **OQ-006 (desktop shell):** the `2026.4-step04-xfce` ISO now provides a working, VM-tested **unbranded Kali XFCE foundation** (LightDM, XFCE session/panel, Whisker menu, Thunar, qterminal, NetworkManager applet, settings, notifications; graphical logout/re-login). Still open: how the KACS custom shell, visual rebranding, panel/dock ownership, and Tauri application integrate with XFCE.
- **OQ-001 (build pinning/provenance):** the XFCE build used the same pinned `kali-live` commit/tag and `kali-last-snapshot` branch; exact ISO hashes, 1,442-package manifest, config snapshot and recovery log are recorded in `build/output/` and `ISO_BUILD.md`. Still open: clean independent builder and bit-for-bit reproducibility.
- **OQ-004 / OQ-005 (firmware/boot modes):** QEMU/KVM UEFI (OVMF, Secure Boot disabled) boot into XFCE was executed; Secure Boot and physical/legacy BIOS remain unverified. VMware could not be tested because it is not installed on the host.
- **OQ-013 / OQ-014 (hardware/packages):** XFCE foundation package selection excludes `kali-linux-default`/tool catalog, records explicit integration packages and graphics/input drivers, and runs on QEMU virtual hardware only; physical Wi-Fi/GPU/audio/input compatibility remains unverified.
- **OQ-002 (installer):** the ISO includes the STEP 04 installer prototype, but the combined Install entry was not re-tested in this desktop run; physical/real dual-boot validation remains open.

## Partially answered by STEP 03

- **OQ-003 (persistence policy):** STEP 03 defines a selective default persistence path set (`/home`, NetworkManager connections, OpenVPN, WireGuard, SSH, `/etc/kacs`), `persistence.conf` validation, ext4/LUKS detection, and fail-safe fallback to temporary live mode when persistence is missing/locked/invalid (`storage/kacs_storage/persistence.py`, `boot/persistence/`). Still open: actual boot/reboot testing, LUKS creation/unlock/recovery, quotas, corruption handling, and ISO integration.
- **OQ-007 (host write confinement):** STEP 03 implements default USB Only Mode, explicit `safe_read`/`workspace` permissions, read-only host mounts, NTFS hibernation/dirty/unknown fail-closed logic, workspace layout creation, and API-level path/symlink escape rejection (`storage/kacs_storage/host_access.py`, `fs_safety.py`). Still open: kernel-level enforcement (mount namespace/privileged controller), physical NTFS/host tests, and real symlink test on Linux; API checks alone are not a kernel security boundary.
- **OQ-002 (installer):** STEP 03 provides read-only installer-readiness discovery (targets, existing OS evidence, filesystem reuse/reformat flags, UEFI/BIOS bootloader mode, running live medium/system disk protection) in `storage/kacs_storage/installer_readiness.py`. Installer technology and destructive operations remain STEP 04 and open.
- **OQ-011 (capacity/layout):** STEP 03 implements configurable 20 GB + 8 GB validation against actual capacity with ADR-018 rejection on 32 GB (`storage/kacs_storage/config.py`, `capacity-check` CLI). Final measured sizing and real device tests remain open.
- **STEP 03 verification boundary:** all storage tests executed on Windows used fake command runners/temporary directories; no ISO was built, no VM/physical USB boot was run, and real Linux mount/SMART/fsck/NTFS operations remain unverified. The symlink-escape test skipped on Windows due to symlink privilege.

## Partially answered by STEP 02

- **OQ-001:** Kali base pinning and build environment are now evidenced for the STEP 02 prototype (pinned upstream commit, snapshot Release date/hash, WSL2 Kali build VM, exact package manifest, keyring verification) in [KALI_BASELINE.md](PROJECT%20DOCS/02_OS_CORE/KALI_BASELINE.md). Release update cadence and bit-for-bit reproducibility remain open.
- **OQ-002 / OQ-003:** The live-build pipeline works for a temporary live session; no installer or persistence is implemented. Both decisions remain open.
- **OQ-004 / OQ-005:** UEFI GRUB live boot is VM-tested; Secure Boot remains unsupported (disabled in OVMF test) and physical firmware/legacy support scope remains open.
- **OQ-013:** Only QEMU virtual hardware (OVMF, host CPU, standard VGA, emulated `e1000` NIC) is tested; physical hardware compatibility is unverified.
- **OQ-014:** A minimal preinstalled live package profile is defined and its names/versions were resolved from `kali-last-snapshot`; optional tool catalog mapping remains open.
- **OQ-018:** Existing assets were used unmodified in the prototype; ownership/redistribution terms remain unverified and open.
- **OQ-020:** Root `LICENSE` exists with preserved Apache-2.0 text; legal/dependency validation remains open.

## Partially answered by STEP 01 research

These findings narrow questions but do not close them:

- **Model existence/license:** Official Qwen3.5-2B and Qwen3.5-4B repositories are published under Apache-2.0. Whether the selected quantized/converted artifacts are redistributable and acceptable remains open (OQ-010, OQ-018/OQ-020).
- **llama.cpp direction:** Qwen3.5 support was merged upstream in 2026, so the candidate is plausible; the runtime commit, artifact format, and measured compatibility remain unverified (OQ-010).
- **XFCE:** XFCE is Kali's default desktop and is a reasonable base candidate; the custom shell integration remains unresolved (OQ-006).
- **Secure Boot:** Stock Kali currently assumes Secure Boot is disabled; no KACS signed boot chain exists (OQ-004).
- **Host storage:** Path confinement cannot be assumed to follow automatically from a read-only mount; a dedicated mechanism and tests are required (OQ-007).

## Closed questions

None yet. When an item closes, move it to a dated "Closed" subsection with the resolution, evidence, and affected ADR.
