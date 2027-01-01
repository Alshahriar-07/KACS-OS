# Decision Log

This is the detailed Architecture Decision Record (ADR) log. The short canonical register is [IMPORTANT_DECISIONS.md](../../IMPORTANT_DECISIONS.md). Product decisions were renumbered 1:1 to the sixteen critical decisions during STEP 01 (2026-12-29); see the migration note at the end.

Format: each ADR records the decision, status, context/reason, consequences, and validation still required. An accepted ADR is a direction, not proof that implementation has occurred.

---

## ADR-001 — Kali Linux foundation

- **Decision:** KACS OS is based on Kali Linux.
- **Status:** Accepted — product decision (2026-12-29).
- **Context:** KACS needs the Kali ecosystem, security tooling, and a maintainable Debian-derived base.
- **Consequences:** Kali package sources and Live Build conventions govern OS assembly. Exact Kali snapshot/release pinning, repository composition, and build-environment reproducibility remain open (OQ-001).
- **Validation:** A reproducible image built from a pinned Kali snapshot with recorded package sources and build inputs.

## ADR-002 — USB Live/Persistent boot

- **Decision:** KACS OS must support booting from USB in Live and Persistent modes.
- **Status:** Accepted — product decision (2026-12-29).
- **Context:** Portability and safe evaluation on borrowed or disposable hardware are core product goals.
- **Consequences:** The image must boot from USB, run a read-only base with a writable session layer, and optionally retain approved data across reboots. Persistence scope, encryption, capacity, and failure behavior remain open (OQ-003, OQ-011).
- **Validation:** Cold boot, reboot, persistence retention, failed-unlock, full-volume, interrupted-shutdown, and removal/recovery tests.

## ADR-003 — Boot menu use and install entries

- **Decision:** The boot menu offers **Live/Persistent Use** and **Install KACS OS**.
- **Status:** Accepted — product decision (2026-12-29).
- **Context:** A single USB entry point should let a user try KACS or install it without hunting for a separate image.
- **Consequences:** The image needs a clear GRUB2 menu with understandable persistence status and a safe fallback. How the install path is integrated into a live-build image is unresolved (OQ-002).
- **Validation:** Boot-menu testing on supported firmware with both paths reachable and persistence availability clearly indicated.

## ADR-004 — Dual-boot safety

- **Decision:** Dual-boot installation must protect existing operating systems and personal files.
- **Status:** Accepted — product/safety requirement (2026-12-29).
- **Context:** Installer disk-selection errors and partition changes are among the highest-impact risks in the project.
- **Consequences:** The installer must show exact disk/partition changes, avoid destructive defaults, require explicit confirmation immediately before writes, abort on ambiguity or unsafe volume state, and never silently format, resize, repartition, overwrite an OS, or alter EFI entries. No installer is trusted without a disposable-disk test matrix.
- **Validation:** Destructive-action, cancellation, failure-recovery, and dual-boot tests on disposable disks/VMs (OQ-002).

## ADR-005 — Opt-in host storage access

- **Decision:** Host internal storage access is opt-in.
- **Status:** Accepted — product decision (2026-12-29).
- **Context:** Users may want a larger workspace than USB persistence while keeping host operating systems and personal files isolated.
- **Consequences:** Nothing on host volumes is mounted or written by default. The user must explicitly select and approve the host workspace. Absence of consent is a safe, normal operating state.
- **Validation:** First-run/opt-in flow tests and tests proving no host access occurs without approval.

## ADR-006 — Confined host writes

- **Decision:** Host writes must remain confined to the approved `KACS/` directory; host volumes are read-only by default.
- **Status:** Accepted — security requirement (2026-12-29).
- **Context:** Accidental or agent-initiated writes outside the workspace could damage a host OS or personal data.
- **Consequences:** Writes are allowed only inside the user-approved `KACS/` directory after filesystem-state validation. Hibernated, dirty, inconsistent, or unsupported volumes remain read-only. Symlink/reparse-point and traversal escapes must be rejected. The mount/namespace mechanism that actually enforces this is unresolved (OQ-007).
- **Validation:** Read-only-default tests, path-confinement tests, filesystem-state tests, and mount-namespace escape review.

## ADR-007 — Brave primary browser

- **Decision:** Brave is the primary browser in KACS OS.
- **Status:** Accepted — product decision (2026-12-29).
- **Context:** The browser is a primary research surface and should have privacy-protective defaults.
- **Consequences:** Brave is the default browser integration and the primary user-facing browsing experience. Packaging source, update mechanism, profile handling, and policy defaults require verification.
- **Validation:** Default-browser configuration, search-engine behavior, privacy-shield defaults, and update tests.

## ADR-008 — DuckDuckGo default search

- **Decision:** DuckDuckGo is the default search engine.
- **Status:** Accepted — product decision (2026-12-29).
- **Context:** Search defaults shape privacy and the out-of-box experience.
- **Consequences:** All shipped browser/default search configuration uses DuckDuckGo unless the user explicitly changes it. No hidden fallback to another provider.
- **Validation:** Configuration inspection and first-run/default-profile tests.

## ADR-009 — Google is not a default dependency

- **Decision:** Google is not a default dependency of KACS OS.
- **Status:** Accepted — product decision (2026-12-29).
- **Context:** KACS should not require a Google account, service, browser, search, DNS, or runtime dependency to deliver its core experience.
- **Consequences:** No default sign-in, search, DNS, browser, or telemetry dependency on Google. Optional user-chosen services are allowed only when explicit and reversible. Network architecture documents must preserve this boundary.
- **Validation:** Dependency/default-configuration audit of the image and first-run flow.

## ADR-010 — Lite and Pro local model profiles

- **Decision:** Lite and Pro local AI model profiles are planned.
- **Status:** Accepted — product decision (2026-12-29); exact artifacts open.
- **Context:** Users need a local model choice that can adapt to different hardware resources.
- **Consequences:** The public profile names are Lite and Pro. The existing candidates are the Qwen3.5 2B family for Lite and Qwen3.5 4B family for Pro, but exact revisions, licenses/notices, quantization, runtime, performance, and packaging are not approved until verified (OQ-010 to OQ-012).
- **Validation:** Model provenance/license review, integrity hashes, compatibility tests, and benchmarks on target hardware.

## ADR-011 — External model training

- **Decision:** Model training happens outside KACS OS.
- **Status:** Accepted — product boundary (2026-12-29).
- **Context:** Training toolchains, datasets, and teacher models are large, sensitive, and unnecessary for users of the operating system.
- **Consequences:** Training/distillation/evaluation tooling belongs to the external maintainer/release pipeline only. No teacher model or training toolchain is included in the OS image. Only verified student artifacts may be packaged.
- **Validation:** Image/package manifest audit and release checklist confirming no training toolchain or teacher artifacts ship.

## ADR-012 — No user-facing Training Lab

- **Decision:** There is no user-facing Training Lab.
- **Status:** Accepted — product boundary (2026-12-29).
- **Context:** Model training is not a KACS OS feature and should not appear as a desktop product surface.
- **Consequences:** No Training Lab, dataset manager, teacher-model UI, or training dashboard is designed, shipped, or exposed in the desktop. `PROJECT DOCS/06_AI_MODEL_DEVELOPMENT/` documents external release work only.
- **Validation:** Desktop surface/manifest review at release.

## ADR-013 — No unrestricted root agent

- **Decision:** The AI agent must not receive unrestricted root access.
- **Status:** Accepted — security requirement (2026-12-29).
- **Context:** A language model is not a security boundary; prompt injection and malformed tool calls are expected threats.
- **Consequences:** The agent runtime stays unprivileged. Privileged operations go through narrow, typed, authenticated interfaces with independent policy checks. No generic root shell/exec endpoint is permitted.
- **Validation:** Threat model, privilege-boundary tests, IPC-authentication tests, and security review (OQ-009).

## ADR-014 — Explicit authorization for high-impact actions

- **Decision:** High-impact agent actions require explicit authorization.
- **Status:** Accepted — security requirement (2026-12-29).
- **Context:** The agent may propose actions whose consequences cannot be undone or that affect system state, storage, or external targets.
- **Consequences:** Approval must identify the exact action and arguments, be granted by the user after the request is formed, and must not be implied by a previous broad request. L3 actions remain disabled by default. Approval UX and binding semantics are open (OQ-009).
- **Validation:** Approval-binding, denial, cancellation, replay, and privilege-escalation tests.

## ADR-015 — Observable, auditable, interruptible agent activity

- **Decision:** Agent activity must be observable and auditable; running work must be interruptible.
- **Status:** Accepted — security requirement (2026-12-29).
- **Context:** Users must be able to understand what the agent is doing, review it afterward, and stop it safely.
- **Consequences:** Tasks, plans, tool requests, approvals, execution, results, findings, and errors emit typed events with task/actor/scope/timestamp and sanitized payload. Users can pause/cancel supported operations. Audit records must be protected from unprivileged agent tampering (OQ-016).
- **Validation:** Event-schema tests, cancellation tests, audit-integrity review, and secret-redaction tests.

## ADR-016 — Preinstalled and optional Kali tool packages

- **Decision:** Kali tools are distributed through preinstalled and optional packages.
- **Status:** Accepted — product decision (2026-12-29).
- **Context:** Bundling every Kali tool would bloat the image and slow updates; users still need a curated, trustworthy catalog.
- **Consequences:** Maintain a verified catalog with a small preinstalled set and optional installation through Package Center. Catalog entries require exact package names, sources, versions, licenses, sizes, architectures, and validation against the pinned repository snapshot. Which packages are preinstalled remains open (OQ-014).
- **Validation:** Pinned-repository metadata checks, image-size measurements, and install/upgrade/rollback tests.

## ADR-017 — Preserve `Assest/` paths and assets

- **Decision:** Preserve the existing root `Assest/` directory spelling (capital `A`) and original asset files until a deliberate migration is approved.
- **Status:** Accepted — repository convention (2026-12-29; derived from pre-STEP-01 convention).
- **Context:** Existing documentation, branding, and future boot/desktop work reference the current files; silent moves or replacements would break provenance. The on-disk directory is spelled `Assest/`; earlier lowercase references in legacy documents were naming drift, now corrected in active documents.
- **Consequences:** Do not rename `Assest/` to `assets/`, overwrite, recolor, crop, or replace originals. Derived variants are new files created only after approval. Integrity hashes are tracked in `tests/fixtures/asset_manifest.json`.
- **Validation:** Repository-integrity tests and asset-manifest checks on every change. The directory contains 10 original files (8 JPEG, 1 PNG, 1 ICO); the STEP 01 brief expected 11, recorded in OQ-022.

## ADR-018 — 32 GB USB layout not approved

- **Decision:** The proposed 20 GB OS + 8 GB persistence allocation on a nominal 32 GB USB is not approved.
- **Status:** Accepted — sizing constraint (2026-12-29; derived from pre-STEP-01 open issue).
- **Context:** Nominal capacity is not usable capacity; the allocation conflicts with the goal of additional free space and leaves inadequate room for overhead, updates, and model artifacts.
- **Consequences:** Do not freeze a USB partition layout from nominal capacity. Measure the image, models, logs, caches, and persistence; a 64 GB USB is a candidate only (OQ-011).
- **Validation:** Measured image/artifact sizes, partition layout simulation, and real USB boot/persistence/update tests.

## ADR-019 — Documentation authority hierarchy

- **Decision:** Root project-context files are canonical; `PROJECT DOCS/` holds detailed specifications; `PLAN/` is a frozen historical archive.
- **Status:** Accepted — engineering governance (2026-12-29, STEP 01).
- **Context:** STEP 01 found overlapping documents, a duplicate design file, conflicting ADR numbering, and conflicting requirement IDs. Two active sources of truth invite drift.
- **Consequences:** Root files `README.md`, `PROJECT_BRAIN.md`, `PROJECT_STATUS.md`, `IMPORTANT_DECISIONS.md`, `OPEN_QUESTIONS.md`, `AI_AGENT_WORK_PROTOCOL.md`, `TRACE.md`, and `CHANGELOG.md` are canonical. `PROJECT DOCS/` is indexed and must not duplicate canonical files; legacy paths remain only as compatibility pointers. `PLAN/` is untouched provenance. Conflicts go to `OPEN_QUESTIONS.md`.
- **Validation:** `scripts/validate_repo.py` checks canonical files, ADR consistency, index coverage, links, and duplicate active content.

## ADR-020 — Target repository structure

- **Decision:** Adopt the domain-separated target repository structure documented in `PROJECT DOCS/01_ARCHITECTURE/REPOSITORY_STRUCTURE.md`; create directories only when they receive real content.
- **Status:** Accepted — engineering governance (2026-12-29, STEP 01).
- **Context:** The repository previously had only assets and documentation. Implementation must separate OS build, boot, desktop, services, AI, workspace, apps, catalog, storage, assets, tests, docs, and release concerns without committing empty scaffolding.
- **Consequences:** STEP 01 creates only `scripts/` and `tests/` because they have real content. Later steps create their domain directory when implementation begins and update the structure document in the same change. No hundreds of empty directories or placeholder code.
- **Validation:** Repository structure review at each step and `scripts/validate_repo.py` baseline checks.

## ADR-021 — Custom KACS installer backend with GTK3 wizard

- **Decision:** The KACS installer prototype is a custom modular Python backend (`installer/kacs_installer/`) with a GTK3 wizard, integrated into the existing Kali live-build ISO and started from a dedicated boot-menu entry (`kacs.installer=1` → `kacs-installer.service`), rather than Calamares or Debian Installer.
- **Status:** Accepted — STEP 04 prototype (2026-12-30). Resolves the technology/integration question of OQ-002 for the prototype; physical-hardware validation, real Windows/Linux dual-boot validation, release packaging, and code ownership review remain open.
- **Context:** Kali Live Build produces live images, while KACS needs a safe install path inside the same image (ADR-003, ADR-004). A custom backend keeps discovery, planning, partitioning, base extraction, system configuration, bootloader setup, and verification in separately testable modules with a single authorization boundary, and can be exercised headless or through the wizard.
- **Consequences:** KACS owns the installer code and its test matrix; the live ISO includes a minimal Xorg/GTK3 stack, GRUB/GRUB-EFI/GRUB-PC, os-prober, efibootmgr, squashfs-tools, mtools, and rsync. Installation modes are Erase Disk, Manual Partitioning, Dual Boot (unallocated space only, existing ESP reused), and Install to USB; destructive actions require a plan-digest-bound confirmation phrase. Secure Boot (OQ-004) remains unsupported. Limitations: no partition resizing, no LUKS/LVM/btrfs/ZFS/RAID, squashfs/rsync base only, physical firmware/hardware unverified.
- **Validation:** Host unit tests (`tests/test_installer_*.py`), Linux loop-device integration test (`scripts/installer_loop_test.py`), GTK `--self-test`/fixture walkthrough, ISO build with package-manifest/contents checks, and QEMU/OVMF virtual-machine runs (`scripts/installer_vm_test.py`); results recorded in `CHANGELOG.md` and `PROJECT DOCS/02_OS_CORE/INSTALLER_AND_DUAL_BOOT.md` / `ISO_BUILD.md`.

---

## Legacy ADR numbering migration (STEP 01, 2026-12-29)

Before STEP 01, `PLAN/PROJECT_MANAGEMENT/DECISIONS.md` and `PROJECT DOCS/17_PROJECT_TRACKING/DECISION_LOG.md` used a five-entry ADR scheme, while `PROJECT DOCS/00_PROJECT_CONTEXT/IMPORTANT_DECISIONS.md` used a different nine-entry scheme (for example, legacy ADR-004 meant "host workspace" in the log but "opt-in host workspace", and legacy ADR-005 meant "existing assets" in the log but "read-only host volumes" in the register). That collision was a documentation defect, not a product change.

Mapping from legacy references:

| Legacy reference | Canonical ADR(s) |
|---|---|
| ADR-001 — Kali foundation | ADR-001 |
| ADR-002 — Browser defaults | ADR-007, ADR-008, ADR-009 |
| ADR-003 — External training / training boundary | ADR-011, ADR-012 |
| ADR-004 — Host workspace | ADR-005, ADR-006 |
| Legacy ADR-005 — Existing assets | ADR-017 |
| Legacy register ADR-005 — Host volumes read-only | ADR-006 |
| Legacy register ADR-006 — No root agent | ADR-013 |
| Legacy register ADR-007 — Agent actions visible/auditable/cancellable | ADR-015 |
| Legacy register ADR-008 — Preserve `assest/` | ADR-017 |
| Legacy register ADR-009 — 32 GB USB sizing issue | ADR-018 |

Frozen `PLAN/` documents retain their legacy numbers; they are historical. Any future ADR must use the next unused number after ADR-021 and must not reuse or renumber an existing ADR.
