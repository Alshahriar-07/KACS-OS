# Changelog

All notable project changes are recorded here in reverse chronological order. This root file is canonical; `PROJECT DOCS/17_PROJECT_TRACKING/CHANGELOG.md` is a compatibility pointer.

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

- Initial planning baseline was created from the KACS OS planning requirements: central documentation set, legacy `assest/` paths, multi-agent work protocol, and the external model-training boundary. These historical statements are preserved in `PLAN/` and earlier commits. Do not silently hide previous decisions.
