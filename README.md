# KACS OS — Kali Agentic Cyber System OS

**Think. Discover. Analyze. Secure.**

KACS OS is a planned, portable, AI-native cybersecurity research operating system built on Kali Linux. It combines a Kali-based live/installable system, a focused desktop experience, local AI assistance, curated security tooling, and an auditable research workspace.

> **Current status (2026-12-31): STEP 04 + XFCE DESKTOP FOUNDATION PROTOTYPE.** STEP 01 established the repository baseline. STEP 02 produced the Kali Live Build pipeline and a prototype live ISO. STEP 03 added a host-tested USB/storage library and persistence templates (no ISO built in STEP 03). STEP 04 added a custom modular installer backend with a GTK3 13-step wizard, integrated it into a rebuilt live ISO (`2026.4-step04`) behind an **Install KACS OS** boot-menu entry, and exercised it on virtual disks/loop devices. The latest `2026.4-step04-xfce` build adds an **unbranded Kali XFCE desktop foundation** (LightDM, XFCE session, Thunar, qterminal, NetworkManager controls, settings, notifications) and was boot-tested in QEMU/KVM with UEFI; VMware was not available. No full KACS visual rebranding/custom shell, AI runtime, or model integration exists yet; physical hardware, persistence boot and real Windows/Linux dual-boot validation remain unverified. See [PROJECT_STATUS.md](PROJECT_STATUS.md), [ISO_BUILD.md](PROJECT%20DOCS/02_OS_CORE/ISO_BUILD.md) and [INSTALLER_AND_DUAL_BOOT.md](PROJECT%20DOCS/02_OS_CORE/INSTALLER_AND_DUAL_BOOT.md).

## Read first

| Document | Purpose |
|---|---|
| [PROJECT_BRAIN.md](PROJECT_BRAIN.md) | Product identity, architecture, constraints, and documentation authority |
| [PROJECT_STATUS.md](PROJECT_STATUS.md) | What actually exists, what is only planned, and the evidence for each claim |
| [IMPORTANT_DECISIONS.md](IMPORTANT_DECISIONS.md) | Canonical product and engineering decision register (ADR summary) |
| [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md) | Unresolved decisions, owners to assign, and validation tasks |
| [AI_AGENT_WORK_PROTOCOL.md](AI_AGENT_WORK_PROTOCOL.md) | Mandatory multi-agent and human contributor workflow |
| [TRACE.md](TRACE.md) | Requirement → specification → implementation → test traceability |
| [CHANGELOG.md](CHANGELOG.md) | Dated project history |

Detailed subsystem specifications live in [PROJECT DOCS/](PROJECT%20DOCS/README.md). Start with its [DOCUMENT_INDEX.md](PROJECT%20DOCS/DOCUMENT_INDEX.md).

## Documentation authority

1. **Root canonical context** — the seven documents listed above are the single source of truth for product context, decisions, status, open questions, and working rules.
2. **Detailed specifications** — `PROJECT DOCS/` holds subsystem-level design documents. They must not contradict the root decisions.
3. **`PLAN/`** — frozen historical planning archive from before STEP 01. It is preserved for provenance, not edited as active guidance, and is not authoritative where it differs from current documents.

When two active documents conflict, do not guess. Record the conflict in [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md) and wait for an integrator decision.

## Repository at a glance

```text
/
├── README.md                     # This entry point
├── PROJECT_BRAIN.md              # Canonical product/architecture context
├── PROJECT_STATUS.md             # Actual implementation status
├── IMPORTANT_DECISIONS.md        # Decision register (ADR-001…ADR-021)
├── OPEN_QUESTIONS.md             # Open decisions and validation tasks
├── AI_AGENT_WORK_PROTOCOL.md     # Multi-agent working rules
├── TRACE.md                      # Requirements traceability
├── CHANGELOG.md                  # Project history
├── Assest/                       # Existing brand/boot/desktop artwork (spelling preserved)
├── PROJECT DOCS/                 # Detailed subsystem specifications and records
├── PLAN/                         # Frozen pre-STEP-01 planning archive
├── boot/                         # GRUB, Plymouth, Syslinux configs + persistence templates
├── installer/kacs_installer/     # STEP 04 installer backend + GTK3 wizard
├── os/live-build/                # Kali Live Build wrapper + variant-kacs overlay
├── storage/kacs_storage/         # STEP 03 storage library/CLI
├── scripts/                      # Validation, VM/loop test harnesses
├── tests/                        # Automated repository, installer, storage tests
├── .editorconfig
├── .gitattributes
└── .gitignore
```

The full target repository structure for the remaining development steps is defined in [REPOSITORY_STRUCTURE.md](PROJECT%20DOCS/01_ARCHITECTURE/REPOSITORY_STRUCTURE.md). Domain directories are created only when real content for that domain lands; no empty scaffold is committed.

The asset directory is intentionally spelled `Assest/`. Do not rename it or replace its files without an approved migration (ADR-017).

## Current verified baseline

- **Product source code:** STEP 02 live-build config (`os/live-build/`, `boot/`); STEP 03 storage subsystem (`storage/kacs_storage/`); STEP 04 installer (`installer/kacs_installer/`).
- **Build system / dependencies:** Kali Live Build (pinned `kali-live` worktree) run from WSL2 Kali; installer uses Python 3 standard library + GTK3/PyGObject at runtime; storage uses Python 3 standard library only.
- **OS image / ISO:** prototype ISOs built in ignored `build/output/` (STEP 02 `2026.4-step02`, STEP 04 `2026.4-step04`, latest `2026.4-step04-xfce` with XFCE desktop foundation); not committed.
- **Product tests:** repository integrity, storage host tests (42), installer model/planning/backend/UI-state tests, Linux loop-device installer integration test, QEMU VM tests. See [PROJECT_STATUS.md](PROJECT_STATUS.md) for the executed counts and evidence.
- **Assets:** 10 files present and checksum-verified (8 JPEG, 1 PNG, 1 ICO). The STEP 01 brief expected 11; the discrepancy is recorded as OQ-022. All 10 actual files are documented in `PROJECT DOCS/04_DESIGN/ASSET_MANIFEST.md` and `tests/fixtures/asset_manifest.json`.
- **ZIP archives required by STEP 01 (`PLAN.zip`, `PROJECT DOCS.zip`):** not present in the workspace; existing `PLAN/` and `PROJECT DOCS/` directories were inspected directly.
- **Git:** repository initialized on `main`; pre-STEP-01 baseline commit followed by the STEP 01 commit; later steps remain uncommitted until authorized.

## Validation

Run from the repository root with Python 3.11+ (standard library only; Pillow is not required):

```powershell
python scripts/validate_repo.py
python -m unittest discover -s tests -v
```

These checks cover canonical documents, decision-register consistency, Markdown links, active documentation index coverage, duplicate active documents, asset checksum/dimension preservation, and the automated installer/storage tests. Step-specific build, loop-device, GUI, and VM test procedures and executed results are documented in [TEST_STRATEGY.md](PROJECT%20DOCS/15_TESTING/TEST_STRATEGY.md), [ISO_BUILD.md](PROJECT%20DOCS/02_OS_CORE/ISO_BUILD.md), and [INSTALLER_AND_DUAL_BOOT.md](PROJECT%20DOCS/02_OS_CORE/INSTALLER_AND_DUAL_BOOT.md).

## Scope reminder

KACS OS is intended for authorized security research, defensive analysis, learning labs, and explicitly scoped work. It must not provide arbitrary-target attack automation, stealth/evasion, credential theft, or unattended destructive disk operations. The AI model is never a security boundary and never receives unrestricted root access.
#
