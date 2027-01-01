# Important Decisions

> Canonical decision register (summary). Detailed context, consequences, and validation notes are recorded in [DECISION_LOG.md](<PROJECT DOCS/17_PROJECT_TRACKING/DECISION_LOG.md>).
>
> Established/renumbered: 2026-12-29 (STEP 01). Legacy ADR numbers from `PLAN/` and the pre-STEP-01 `PROJECT DOCS/` files are superseded; see the mapping note in the Decision Log.

## Product decisions (ADR-001 … ADR-016)

| ID | Decision | Status |
|---|---|---|
| ADR-001 | KACS OS is based on Kali Linux. | Accepted — product decision |
| ADR-002 | KACS OS must support USB Live/Persistent boot. | Accepted — product decision |
| ADR-003 | The boot menu offers Live/Persistent Use and Install KACS OS. | Accepted — product decision |
| ADR-004 | Dual-boot installation must protect existing operating systems and personal files. | Accepted — product/safety requirement |
| ADR-005 | Host storage access is opt-in. | Accepted — product decision |
| ADR-006 | Host writes must remain confined to the approved `KACS/` directory; host volumes are read-only by default. | Accepted — security requirement |
| ADR-007 | Brave is the primary browser. | Accepted — product decision |
| ADR-008 | DuckDuckGo is the default search engine. | Accepted — product decision |
| ADR-009 | Google is not a default dependency. | Accepted — product decision |
| ADR-010 | Lite and Pro local AI model profiles are planned. | Accepted — product decision; artifact selection open |
| ADR-011 | Model training happens outside KACS OS. | Accepted — product boundary |
| ADR-012 | There is no user-facing Training Lab. | Accepted — product boundary |
| ADR-013 | The AI agent must not receive unrestricted root access. | Accepted — security requirement |
| ADR-014 | High-impact agent actions require explicit authorization. | Accepted — security requirement |
| ADR-015 | Agent activity must be observable and auditable; running work must be interruptible. | Accepted — security requirement |
| ADR-016 | Kali tools are distributed through preinstalled and optional packages. | Accepted — product decision |

## Engineering/governance decisions (ADR-017 … ADR-021)

| ID | Decision | Status |
|---|---|---|
| ADR-017 | Preserve the existing root `Assest/` directory spelling (capital A) and original asset files. | Accepted — repository convention |
| ADR-018 | 20 GB OS + 8 GB persistence on a nominal 32 GB USB is not approved. | Accepted — sizing constraint; final layout open |
| ADR-019 | Root project-context files are canonical; `PROJECT DOCS/` holds detailed specs; `PLAN/` is a frozen historical archive. | Accepted — STEP 01 |
| ADR-020 | Use the documented domain-separated target repository structure and create directories only when they receive real content. | Accepted — STEP 01 target structure |
| ADR-021 | The KACS installer prototype is a custom modular Python backend with a GTK3 wizard integrated into the live-build ISO (boot-menu entry with `kacs.installer=1`), not Calamares or Debian Installer. | Accepted — STEP 04 prototype; OQ-002 prototype question resolved, physical-hardware and release validation still open |

## Proposed, not decided

The candidate technology stack (Live Build details, GRUB2/systemd, SquashFS/OverlayFS, LUKS2, XFCE, Tauri 2/React/TypeScript/Rust, Python/FastAPI/asyncio, llama.cpp, SQLite, Playwright, D-Bus/Polkit/controller IPC) is **not** automatically an accepted implementation decision. Each item requires prototype evidence and, where it changes a product boundary or selects a commitment, a dated ADR.

## Change process

- Do not silently reverse, weaken, or delete a decision.
- Propose a change with context, alternatives, consequences, affected documents, and validation evidence.
- The documentation integrator updates `DECISION_LOG.md`, this register, and all affected canonical/subsystem documents in one coherent change set.
- If the decision is unresolved, add it to [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md); do not encode a guess as an accepted ADR.
