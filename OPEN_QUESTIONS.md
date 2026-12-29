# Open Questions

> Register of unresolved product, architecture, and engineering questions. Do not invent answers. Each item needs an assigned owner and validation evidence before it can close. Last reviewed: 2026-12-29 (STEP 01).

## How to use this register

- An open question is not permission to guess. If work depends on an unresolved answer, stop at the decision boundary or implement only the reversible, non-committing part.
- Closing an item requires a dated resolution note with evidence and linked ADR/spec updates.
- New questions receive the next unused `OQ-###` identifier.

## Release-blocking and architecture questions

| ID | Priority | Question | Why it blocks / validation needed | Owner |
|---|---|---|---|---|
| OQ-001 | P0 | Which Kali snapshot/release is pinned for each build, and on what clean build environment? | Rolling packages drift. Reproducibility requires a pinned snapshot, recorded package versions, and a documented Kali/Debian build host. Current host is Windows; no Kali build environment has been verified. | TBD |
| OQ-002 | P0 | Which installer technology and integration path can deliver **Live/Persistent Use** and **Install KACS OS** from one KACS image while meeting ADR-004? | Upstream Kali builds Live images with `kali-live`/live-build and Installer images with `kali-installer`/simple-cdd/Debian Installer. KACS needs an install path inside a live image. Calamares vs another approach must be prototyped on disposable disks; no installer is selected. | TBD |
| OQ-003 | P0 | What exactly persists in Live Persistent mode, with what encryption, quotas, and failure behavior? | Kali's documented encrypted persistence overlays persistent changes on the root via `persistence.conf` (`/ union`). KACS needs a deliberate policy: selective vs full persistence, LUKS2 parameters, key/recovery, size limits, corruption handling, and fail-closed unlock behavior. | TBD |
| OQ-004 | P0 | Is Secure Boot support in initial-release scope? | Kali documentation states the stock kernel is not signed for Secure Boot and instructs users to disable it. Supporting Secure Boot requires a validated signed boot chain; otherwise KACS must state clearly that Secure Boot is unsupported/disabled. | TBD |
| OQ-005 | P1 | Which firmware/boot modes are supported: UEFI only, or UEFI plus legacy BIOS? | Determines GRUB build, ISO layout, and the test matrix. Do not claim legacy or Secure Boot support without tests. | TBD |
| OQ-006 | P0 | How is the KACS shell integrated with an XFCE session, and which components are replaced vs configured? | Tauri is an application runtime, not a window manager, panel, or session. Panel/dock, window management, session startup, tray, lock screen, and accessibility ownership must be decided before desktop work. | TBD |
| OQ-007 | P0 | What mechanism enforces "host read-only by default, writes only inside `KACS/`", and which host filesystems are supported? | A filesystem is normally mounted read-only or read-write as a unit. A narrow mount namespace/service or mediated mount strategy must be designed and tested for traversal, symlink/reparse-point, NTFS/exFAT semantics, dirty/hibernated volumes, and fail-closed behavior. | TBD |
| OQ-008 | P0 | How is target scope enforced for arbitrary Kali CLI/network tools, not only typed tools? | Prompt rules are not enforcement. Options must be evaluated for deterministic tool allowlists, argument validation, network namespace/egress policy, DNS handling, and shared infrastructure/CNAME/IP/SNI edge cases. No option is selected yet. | TBD |
| OQ-009 | P0 | What is the privileged controller's IPC/authorization/approval design? | Must settle transport (D-Bus/Polkit, local socket, or combination), peer authentication, action schema/versioning, user identity mapping, exact-action approval binding, cancellation, rate limits, and replay protection. D-Bus, Polkit, and Rust are candidates only. | TBD |
| OQ-010 | P0 | What exact Lite/Pro model revisions and runtime artifacts will be used, and how are they produced/verified? | Qwen3.5-2B/4B official model repositories exist under Apache-2.0, but they are multimodal Transformers-format models. GGUF/quantized artifacts need recorded source revision, conversion/quantization provenance, hash, license/notice review, pinned llama.cpp commit, and benchmark/eval evidence. No artifact is approved. | TBD |
| OQ-011 | P0 | Are models bundled in the ISO, offered as a verified first-boot download, or both? What final USB capacity/layout follows from measurements? | Both models and persistence affect image size. ADR-018 rejects the 20 GB + 8 GB layout on a nominal 32 GB drive. Measure ISO, models, EFI/boot, filesystem overhead, updates, and free-space headroom before selecting media (64 GB is only a candidate). | TBD |
| OQ-012 | P0 | Is 8 GB RAM a valid minimum target for the intended experience, especially Pro + desktop + browser? | Model weights, KV cache/context, desktop, and browser compete for memory. A 4B-class model plus context on 8 GB is at best constrained and unverified. Decide whether 8 GB means Lite-only reduced context, or raise the practical baseline; benchmark before publishing requirements. | TBD |
| OQ-013 | P1 | What is the supported hardware test matrix (CPU/GPU, Wi-Fi, storage, audio, input, laptops/desktops)? | Kali base support does not prove KACS hardware compatibility. Need target devices, firmware coverage, fallback behavior, and a documented unsupported-device experience. | TBD |
| OQ-014 | P1 | Which Kali packages are preinstalled, which are optional, and which catalog names map to real packages? | The catalog lists research names, not validated package IDs. Validate against the pinned repository snapshot for package name, version, license, architecture, size, dependencies, and maintenance status. | TBD |
| OQ-015 | P1 | What are the update, rollback, and recovery models for live, installed, desktop, runtime, and model artifacts? | Immutable-image updates and package updates need separate channels, signing/verification, atomicity/recovery, persistence compatibility, and user-data preservation. No update mechanism has been selected. | TBD |
| OQ-016 | P1 | How are SQLite state, audit logs, and evidence protected, retained, exported, and checked for tampering? | The agent must not be able to erase its own audit trail. Decide storage location, permissions, append-only/tamper-evident design, encryption at rest, rotation/retention, export/deletion, and crash consistency. | TBD |
| OQ-017 | P1 | Which credential vault/keyring integration holds API tokens and secrets? | Secrets must not live in plaintext config, SQLite, logs, or command history. Select a supported OS mechanism after the Kali base is fixed; avoid adding an unnecessary secret-store technology. | TBD |
| OQ-018 | P1 | What are the ownership/license/redistribution terms of the existing `Assest/` artwork? | No asset license file or provenance record exists. Confirm rights before distributing images or reusing artwork; the banner carries an author name. | TBD |
| OQ-019 | P2 | Should `banner.jpeg` wording and the missing `mark.png` reference be corrected? | The banner reads "KALI AGENTIC CYBER SYSTEM OS" while the product identity is "KALI AGENTIC CYBER SECURITY OS". `main Design system.md` referenced `mark.png`, which does not exist. Originals were preserved; decide whether to keep, derive approved variants, or replace. | TBD |
| OQ-020 | P1 | What license governs the KACS OS repository and what dependency/license policy applies? | No root `LICENSE` exists. Before accepting third-party code/assets/models or publishing images, define repository licensing, allowed dependency licenses, attribution/NOTICE handling, and SBOM expectations. | TBD |
| OQ-021 | P1 | What evaluation suite, thresholds, and target hardware define acceptable Lite/Pro quality and safety? | Model quality/safety claims need a held-out benchmark covering tool-call validity, scope/permission compliance, prompt-injection resistance, cancellation/recovery, latency, and RAM/VRAM. A benchmark score is not proof of safe autonomy. | TBD |
| OQ-022 | P1 | Why does the STEP 01 brief expect 11 existing asset files when `Assest/` contains 10 (8 JPEG, 1 PNG, 1 ICO)? | No 11th file exists anywhere in the workspace. The manifest documents the 10 actual files exactly and does not invent a missing file. Confirm whether an intended file (for example a missing mark image) was never supplied or whether the expected count was mistaken. | TBD |

## Partially answered by STEP 01 research

These findings narrow questions but do not close them:

- **Model existence/license:** Official Qwen3.5-2B and Qwen3.5-4B repositories are published under Apache-2.0. Whether the selected quantized/converted artifacts are redistributable and acceptable remains open (OQ-010, OQ-018/OQ-020).
- **llama.cpp direction:** Qwen3.5 support was merged upstream in 2026, so the candidate is plausible; the runtime commit, artifact format, and measured compatibility remain unverified (OQ-010).
- **XFCE:** XFCE is Kali's default desktop and is a reasonable base candidate; the custom shell integration remains unresolved (OQ-006).
- **Secure Boot:** Stock Kali currently assumes Secure Boot is disabled; no KACS signed boot chain exists (OQ-004).
- **Host storage:** Path confinement cannot be assumed to follow automatically from a read-only mount; a dedicated mechanism and tests are required (OQ-007).

## Closed questions

None yet. When an item closes, move it to a dated "Closed" subsection with the resolution, evidence, and affected ADR.
