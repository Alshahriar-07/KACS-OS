# KACS OS — Kali Agentic Cyber Security OS

**Think. Discover. Analyze. Secure.**

KACS OS is a planned, portable, AI-native cybersecurity research operating system built on Kali Linux. It combines a Kali-based live/installable system, a focused desktop experience, local AI assistance, curated security tooling, and an auditable research workspace.

> **Current status (2026-12-29): PLANNING + ENGINEERING FOUNDATION.** No OS image, desktop shell, installer, agent runtime, model integration, or product test suite exists yet. STEP 01 established the repository baseline, integrated the documentation, recorded architecture findings, and added repository-integrity checks. See [PROJECT_STATUS.md](PROJECT_STATUS.md).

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
├── IMPORTANT_DECISIONS.md        # Decision register (ADR-001…ADR-020)
├── OPEN_QUESTIONS.md             # Open decisions and validation tasks
├── AI_AGENT_WORK_PROTOCOL.md     # Multi-agent working rules
├── TRACE.md                      # Requirements traceability
├── CHANGELOG.md                  # Project history
├── Assest/                       # Existing brand/boot/desktop artwork (spelling preserved)
├── PROJECT DOCS/                 # Detailed subsystem specifications and records
├── PLAN/                         # Frozen pre-STEP-01 planning archive
├── scripts/                      # Repository validation and maintenance tooling
├── tests/                        # Automated repository-integrity tests
├── .editorconfig
├── .gitattributes
└── .gitignore
```

The full target repository structure for the remaining development steps is defined in [REPOSITORY_STRUCTURE.md](PROJECT%20DOCS/01_ARCHITECTURE/REPOSITORY_STRUCTURE.md). Domain directories are created only when real content for that domain lands; no empty scaffold is committed.

The asset directory is intentionally spelled `Assest/`. Do not rename it or replace its files without an approved migration (ADR-017).

## Current verified baseline

- **Product source code:** none.
- **Build system / dependencies:** none.
- **OS image / ISO:** none built.
- **Product tests:** none; only repository-integrity tests exist.
- **Assets:** 10 files present and checksum-verified (8 JPEG, 1 PNG, 1 ICO). The STEP 01 brief expected 11; the discrepancy is recorded as OQ-022. All 10 actual files are documented in `PROJECT DOCS/04_DESIGN/ASSET_MANIFEST.md` and `tests/fixtures/asset_manifest.json`.
- **ZIP archives required by STEP 01 (`PLAN.zip`, `PROJECT DOCS.zip`):** not present in the workspace; existing `PLAN/` and `PROJECT DOCS/` directories were inspected directly.
- **Git:** repository initialized on `main`; pre-STEP-01 baseline commit followed by the STEP 01 commit.

## Validation

Run from the repository root with Python 3.11+ (standard library only; Pillow is not required):

```powershell
python scripts/validate_repo.py
python -m unittest discover -s tests -v
```

These checks cover canonical documents, decision-register consistency, Markdown links, active documentation index coverage, duplicate active documents, and asset checksum/dimension preservation. They do **not** validate any OS feature, because none is implemented.

## Scope reminder

KACS OS is intended for authorized security research, defensive analysis, learning labs, and explicitly scoped work. It must not provide arbitrary-target attack automation, stealth/evasion, credential theft, or unattended destructive disk operations. The AI model is never a security boundary and never receives unrestricted root access.
