# Requirements Traceability

> Canonical requirement traceability. Last updated: 2026-12-29 (STEP 01).
> This file supersedes the legacy `PROJECT DOCS/17_PROJECT_TRACKING/TRACE.md` and reconciles the KOS-001..KOS-014 conflict between `PLAN/PRODUCT/FEATURE_MATRIX.md` and the earlier TRACE table.

## Canonical requirements

Status values: `PLANNED` or `RESEARCH`. No requirement has an implementation or passing test in STEP 01; every such cell is explicitly `None — not started` or `TBD`.

| Requirement ID | Requirement | Specification | Implementation | Test | Status | ADRs / open questions |
|---|---|---|---|---|---|---|
| KOS-001 | Kali-based bootable USB | `PROJECT DOCS/02_OS_CORE/LIVE_BUILD.md` | None — not started | Boot test TBD | PLANNED | ADR-001, ADR-002, ADR-003, OQ-001 |
| KOS-002 | Live/Persistent boot mode | `PROJECT DOCS/02_OS_CORE/FILESYSTEM_AND_PERSISTENCE.md` | None — not started | Persistence test TBD | RESEARCH | ADR-002, OQ-003 |
| KOS-003 | Safe installer with dual-boot review | `PROJECT DOCS/02_OS_CORE/INSTALLER_AND_DUAL_BOOT.md` | None — not started | Disposable-disk test TBD | RESEARCH | ADR-003, ADR-004, OQ-002 |
| KOS-004 | Custom desktop shell | `PROJECT DOCS/03_DESKTOP/DESKTOP_SHELL.md` | None — not started | Session test TBD | PLANNED | OQ-006 |
| KOS-005 | Local Lite/Pro model runtime | `PROJECT DOCS/05_AI_SYSTEM/MODEL_MANAGER_AND_INFERENCE.md` | None — not started | Model benchmark TBD | RESEARCH | ADR-010, ADR-011, ADR-012, OQ-010, OQ-011, OQ-012, OQ-021 |
| KOS-006 | Permissioned AI agent | `PROJECT DOCS/05_AI_SYSTEM/TOOL_PROTOCOL_AND_PERMISSIONS.md` | None — not started | Policy tests TBD | PLANNED | ADR-013, ADR-014, OQ-009 |
| KOS-007 | Scope manager | `PROJECT DOCS/10_RESEARCH_WORKSPACE/RESEARCH_WORKSPACE.md` | None — not started | Scope-enforcement test TBD | PLANNED | ADR-014, OQ-008 |
| KOS-008 | Activity/audit timeline | `PROJECT DOCS/05_AI_SYSTEM/MEMORY_AND_EVENTS.md` | None — not started | Event-schema and cancellation tests TBD | PLANNED | ADR-015, OQ-016 |
| KOS-009 | Package Center | `PROJECT DOCS/09_KALI_TOOLS/TOOL_CATALOG_POLICY.md` | None — not started | Catalog and install tests TBD | PLANNED | ADR-016, OQ-014 |
| KOS-010 | Host KACS workspace | `PROJECT DOCS/12_STORAGE/HOST_WORKSPACE.md` | None — not started | Path/mount confinement tests TBD | RESEARCH | ADR-005, ADR-006, OQ-007 |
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

## Trace rules

- Add a row for every approved requirement.
- Never mark implementation complete without a real code location and reproducible test evidence.
- Keep specification paths real and relative to the repository root.
