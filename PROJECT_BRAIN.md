# KACS OS — PROJECT BRAIN

> Canonical project context. Read this before making any project change.
>
> Authority: repository root canonical context (ADR-019) · Last integrated: 2026-12-31 (STEP 04 + XFCE desktop foundation) · Status: engineering baseline with STEP 02 boot configs, STEP 03 storage subsystem, STEP 04 installer prototype and Kali XFCE desktop foundation; see PROJECT_STATUS.md for executed evidence and limits.

## 1. Identity

**KACS OS** means **Kali Agentic Cyber Security OS**. It is planned as a portable, AI-native cybersecurity research operating system built on Kali Linux. The product direction is a real operating system and workstation experience, not a browser dashboard that merely imitates an OS.

- **Tagline:** Think. Discover. Analyze. Secure.
- **Primary use:** authorized cybersecurity research, defensive analysis, learning labs, system diagnostics, evidence handling, and explicitly scoped bug-bounty work.
- **Product boundary:** KACS is not an arbitrary-target attack platform. Scope and permission enforcement belong in deterministic system components, not in model prompts.

## 2. Confirmed product decisions

The summary table is canonical for quick reading; full records, consequences, and validation notes are in [DECISION_LOG.md](<PROJECT DOCS/17_PROJECT_TRACKING/DECISION_LOG.md>). Details in this document must not weaken these decisions.

| ADR | Decision |
|---|---|
| ADR-001 | KACS OS is based on Kali Linux. |
| ADR-002 | KACS OS must support USB Live/Persistent boot. |
| ADR-003 | The boot menu offers **Live/Persistent Use** and **Install KACS OS**. |
| ADR-004 | Dual-boot installation must protect existing operating systems and personal files. |
| ADR-005 | Host storage access is opt-in. |
| ADR-006 | Host writes are confined to the approved `KACS/` directory; host volumes are read-only by default. |
| ADR-007 | Brave is the primary browser. |
| ADR-008 | DuckDuckGo is the default search engine. |
| ADR-009 | Google is not a default dependency. |
| ADR-010 | Lite and Pro local AI model profiles are planned. |
| ADR-011 | Model training happens outside KACS OS. |
| ADR-012 | There is no user-facing Training Lab. |
| ADR-013 | The AI agent must not receive unrestricted root access. |
| ADR-014 | High-impact agent actions require explicit authorization. |
| ADR-015 | Agent activity must be observable and auditable; running work must be interruptible. |
| ADR-016 | Kali tools are distributed through a curated set of preinstalled packages plus optional packages. |
| ADR-017 | Preserve the existing `Assest/` directory spelling (capital A) and asset files until a deliberate migration is approved. |
| ADR-018 | The proposed 20 GB OS + 8 GB persistence layout on a nominal 32 GB USB is not approved. |
| ADR-019 | Root project-context documents are canonical; `PROJECT DOCS/` holds detailed specifications; `PLAN/` is a frozen historical archive. |
| ADR-020 | The target repository structure separates engineering domains and creates directories only when they receive real content. |
| ADR-021 | The installer prototype is a custom modular Python backend with a GTK3 wizard, integrated into the live-build ISO via a `kacs.installer=1` boot entry (not Calamares/Debian Installer). |

The full register is [IMPORTANT_DECISIONS.md](IMPORTANT_DECISIONS.md). Decisions may only change through a dated ADR update in the Decision Log and a corresponding update here.

## 3. Product vision and workflows

KACS should give a user one coherent workstation in which they can:

1. Boot from USB and choose **Live/Persistent Use** or **Install KACS OS**.
2. Complete first-run hardware, network, privacy, and storage setup.
3. Create a research project, record authorization, and define in-scope and excluded assets.
4. Use approved Kali tools, terminal, browser, and AI assistance with visible actions and approvals.
5. Review observations, evidence, findings, and generated reports.
6. Export project artifacts and shut down safely.

The planned surfaces are desktop and panel/dock, launcher, window/session lifecycle, notifications, system settings, terminal, Brave browser, research workspace, Package Center, storage/network views, and the AI activity/approval timeline.

## 4. Operating modes

- **Live temporary:** runs from the read-only image plus a disposable writable layer; changes are discarded at shutdown.
- **Live persistent:** runs from the read-only image plus a persistence store so approved data/configuration survives reboot. Persistence is not a backup.
- **Installed system:** conventional installation on internal or external storage, subject to the safety requirements of ADR-004.

Encrypted persistence (LUKS2 + ext4) is a candidate design, not yet an approved final configuration. The exact persistence scope, unlock/recovery process, size limits, and failure behavior remain open (OQ-003).

**STEP 03 status:** storage detection/policy code in `storage/kacs_storage/` implements reporting of temporary/persistent/installed modes, selective persistence path validation (`persistence.conf` with `/home`, NetworkManager, OpenVPN, WireGuard, SSH, `/etc/kacs`), `crypto_LUKS` locked detection, and fail-safe fallback to temporary mode. Actual live/encrypted/reboot boot tests were **not executed** because no ISO was built in STEP 03 (explicit instruction) and no VM boot test was run.

**STEP 04 + XFCE status (2026-12-31):** the `2026.4-step04-xfce` ISO adds the unbranded Kali XFCE desktop foundation and was boot-tested in QEMU/KVM UEFI (desktop, applications, network controls, settings, notifications, LightDM logout/re-login verified). Persistence boot integration remains unwired/unverified; the combined Install entry was not re-tested in the desktop run.

## 5. Architecture — candidates and trust boundaries

The technology list below is a **candidate direction requiring prototypes** unless noted otherwise. Architecture validation evidence and risks are in [ARCHITECTURE_VALIDATION.md](<PROJECT DOCS/01_ARCHITECTURE/ARCHITECTURE_VALIDATION.md>).

| Layer | Candidate technology | Current disposition |
|---|---|---|
| OS foundation | Kali Linux, pinned repository snapshot | Confirmed foundation; exact snapshot pin open |
| Image build | Kali Live Build (`kali-live` / live-build) | Candidate; build host and reproducibility open |
| Boot | GRUB2, UEFI, optionally legacy BIOS where validated | Candidate; Secure Boot not assumed |
| Init/services | systemd, initramfs-tools | Candidate |
| Live filesystem | SquashFS read-only base + OverlayFS writable layer | Candidate |
| Persistence | ext4 partition, optionally inside LUKS2 | Candidate; semantics/encryption open |
| Desktop session | XFCE as base, integrated incremental KACS shell | Kali XFCE foundation implemented and VM-tested in `2026.4-step04-xfce`; KACS visual rebranding/custom shell integration open (OQ-006) |
| Desktop shell UI | Tauri 2 + React + TypeScript + Vite + Rust | Candidate; not a complete desktop on its own |
| Privileged boundary | Restricted Rust system controller over authenticated local IPC, with OS authorization (D-Bus/Polkit/capabilities/sandboxing as appropriate) | Candidate; API/IPC open |
| Agent runtime | Python 3, asyncio, FastAPI, Pydantic | Candidate; unprivileged |
| Local state/events | SQLite + typed event stream (SSE or equivalent) | Candidate |
| Inference | llama.cpp-compatible runtime after exact artifact compatibility tests | Candidate; version-sensitive |
| Browser automation | Playwright with an isolated, agent-owned profile | Candidate; never reuse personal browser state |
| Packaging/catalog | Curated package catalog with preinstalled and optional Kali packages | Confirmed distribution model; package selection open |
| Installer | Custom modular Python backend + GTK3 wizard with `kacs.installer=1` boot entry (ADR-021) | Prototype implemented and included in STEP 04 / XFCE ISO; combined Entry re-test and physical validation open |

### 5.1 Logical layers

1. Boot and OS foundation.
2. Desktop session and shell.
3. System services and privileged controller.
4. AI runtime, model manager, and local inference.
5. Security tools, Package Center, and research workspace.
6. Evidence, reporting, release, and recovery pipeline.

### 5.2 Trust boundaries

- **Agent runtime is unprivileged.** It never runs as unrestricted root and never gets a generic root-shell endpoint.
- **The model proposes; deterministic code decides.** Schemas, scope, permissions, resource limits, and result checks are enforced outside the language model.
- **Privileged requests** pass through the restricted system controller over authenticated local IPC. The controller validates peer identity, arguments, paths, limits, and current authorization state; unknown operations are denied.
- **User approval is explicit for high-impact actions.** An approval is bound to the exact action being approved, not to a broad standing privilege.
- **Desktop UI is not a security boundary.** Compromising a webview must not imply host privilege.
- **External content is untrusted.** Web pages, documents, tool output, and model responses cannot override system policy.
- **Host storage is isolated.** Host partitions are read-only by default; optional writes are confined to an approved `KACS/` directory after filesystem-state validation. STEP 03 enforces this in the storage API (`storage/kacs_storage/host_access.py`, `fs_safety.py`): default USB Only Mode, explicit `safe_read`/`workspace` permissions, `ENABLE KACS WORKSPACE` phrase, NTFS hibernation/dirty/unknown fail-closed logic, and workspace path/symlink checks. Kernel-level write confinement remains unproven (OQ-007).

### 5.3 AI runtime and agent cycle

Candidate components: planner, tool router, scope/permission policy engine, execution supervisor, observation collector, verifier, memory/context manager, model manager, event stream, and report generator.

Planned cycle:

`understand goal → structured plan → authorization/scope check → typed tool selection → argument/schema validation → permission decision (and approval when required) → bounded execution → structured observation → verification → replan or stop → report`

Simple deterministic tasks should use direct handlers rather than unnecessary model round trips. Every tool must declare: stable name, purpose, JSON input schema, permission level, scope requirements, handler, timeout, output schema, audit fields, cancellation behavior, and error contract.

Permission levels from the existing design:

- **L0:** read-only inspection.
- **L1:** operations inside an approved KACS workspace.
- **L2:** controlled system configuration with explicit approval.
- **L3:** high-impact administration; disabled by default and requiring deliberate confirmation.

Major unresolved enforcement questions: how network scope is enforced for arbitrary CLI tools, how approvals are bound and cancelled, and how the privileged controller is reached securely (OQ-008, OQ-009).

### 5.4 AI model profiles

Two student-model profiles are planned, not yet selected or packaged:

- **Lite:** Qwen3.5 2B family candidate.
- **Pro:** Qwen3.5 4B family candidate.

STEP 01 upstream review found that official `Qwen/Qwen3.5-2B` and `Qwen/Qwen3.5-4B` repositories exist and are tagged Apache-2.0; they are multimodal (vision encoder) hybrid models with a native 262,144-token context. That does **not** settle packaging. Exact revisions, conversion/quantization artifacts, runtime compatibility, disk/RAM use, licenses/notices for derived artifacts, and evaluation remain release blockers (OQ-010 to OQ-012).

`llama.cpp` support for Qwen3.5 exists upstream but is recent and version-sensitive. Official Qwen materials do not present GGUF artifacts as the primary distribution format. Any GGUF used by KACS must have recorded source revision, conversion/quantization provenance, hashes, and a pinned runtime commit; a third-party conversion is not automatically an official artifact.

Model training/distillation/dataset work happens **outside** KACS OS in the maintainer/release pipeline. No training toolchain or teacher model is shipped, and there is no user-facing Training Lab, dataset manager, or training dashboard.

### 5.5 Browser, network, and automation

- Brave is the primary user browser with DuckDuckGo as default search.
- Google is not a default dependency or default search/configuration target.
- Firefox may be offered as an optional secondary browser.
- Playwright automation uses an isolated agent-owned profile and browser state; it must never silently attach to personal cookies, sessions, or saved credentials.
- Network services candidates: NetworkManager, nftables, DNS/proxy management, and WireGuard/OpenVPN client configuration. KACS does not supply a VPN subscription/service and must not claim a kill switch or security state is active without verifying it from the system.

### 5.6 Security workspace

Planned project lifecycle: create project → record authorization → define in-scope and excluded assets → select workflow → collect observations → review evidence → create findings → generate report → export/archive.

Scope changes must be versioned and auditable. Evidence records should include timestamp, source, project, tool/version, hashes, and sanitized metadata; secrets and unnecessary personal data must not be collected. Reports must distinguish verified observations, hypotheses/AI suggestions, and unverified model output.

## 6. Storage model

### 6.1 Domains

1. Read-only OS image.
2. USB persistence.
3. Optional host `KACS/` workspace.
4. Model artifacts (wherever packaged or stored with approval).
5. Package/browser/inference caches (disposable, bounded).
6. Projects, evidence, reports, and audit logs.

### 6.2 Optional host workspace (STEP 03 implemented layout)

```text
KACS/
├── Applications/
├── Models/
├── Projects/
├── Cache/
├── Downloads/
└── UserData/
```

STEP 03 uses this capitalized layout (`storage/kacs_storage/host_access.py`), superseding the earlier nested planning sketch. Expandable data (applications, models, cache, projects, downloads) belongs on internal/installed storage via the workspace; only critical configurations belong on USB persistence.

Rules enforced by the STEP 03 storage API: default USB Only Mode (host partitions not mounted); read-only host mounts by default (`ro,nosuid,nodev,noexec`); explicit `safe_read` or `workspace` permission (workspace requires `--confirm` plus exact phrase `ENABLE KACS WORKSPACE`); validate filesystem state before enabling writes; keep hibernated/dirty/inconsistent Windows volumes read-only (fail-closed when `ntfsinfo` is missing); never create directories silently (separate confirmed `workspace-create`, mount points must already exist); confine workspace paths to `<mount>/KACS/` and reject path traversal, absolute paths and symlink escapes; never touch host EFI, bootloader, OS directories, or unrelated personal folders. If the workspace is unavailable, use read-only access, USB persistence for critical config, or a temporary session.

**Technical risk (still open, OQ-007):** API-level path checks are not a kernel security boundary. Read-only default plus selective write access is not a simple mount flag; the confinement mechanism (for example a narrowly scoped mount namespace/service exposing only the approved directory) must be designed and proven before host-write confinement is claimed at OS level. Live-medium, host-read-only, workspace and NTFS logic are verified only by fake-runner host unit tests in STEP 03.

### 6.3 USB sizing warning

The earlier proposal of 20 GB OS + 8 GB persistence on a nominal 32 GB USB is **not approved** (ADR-018). It leaves insufficient room for partition metadata, EFI/boot areas, filesystem overhead, both model artifacts, growth, and the desired free space. Final sizing must use measured image/model/update sizes; a 64 GB USB is a candidate only. STEP 03 implements configurable capacity validation (`storage/kacs_storage/config.py`, `capacity-check` CLI): the 20 GB + 8 GB default requires ~39.6 GB including reserve/overhead and is rejected on 32 GB; 64 GB passes. No partitioning or formatting is performed in STEP 03 (reserved for STEP 04 installer).

## 7. Existing assets

Current repository path (spelling preserved):

```text
Assest/
├── Boot/
│   ├── Bootpage.jpeg
│   └── grub-background.jpeg
├── Wallpaper/
│   ├── 01.jpeg
│   ├── 02.jpeg
│   ├── 03.jpeg
│   ├── 04.jpeg
│   └── Default.jpeg
├── banner.jpeg
├── icon.ico
└── icon.png
```

All ten existing files were present and decoded successfully during STEP 01. Sizes, dimensions, SHA-256 hashes, intended usage, and validation status are recorded in [ASSET_MANIFEST.md](<PROJECT DOCS/04_DESIGN/ASSET_MANIFEST.md>). Do not overwrite, rename, recolor, crop, or replace these originals; derived boot/theme variants must be new files after approval. The XFCE build copies the original wallpapers byte-for-byte to `/usr/share/kacs/assets/wallpapers/` for later rebranding without applying them; asset hashes remain unchanged.

The STEP 01 brief expected eleven files; only ten exist (8 JPEG, 1 PNG, 1 ICO). No eleventh file was found anywhere in the workspace. This discrepancy is recorded as OQ-022; no file was invented.

Known asset documentation issues: `main Design system.md` referenced a `mark.png` that does not exist (the active design spec now marks it as missing), and `banner.jpeg` contains the wording "KALI AGENTIC CYBER SYSTEM OS" while the product identity here is "KALI AGENTIC CYBER SECURITY OS". Both are recorded as open questions (OQ-019); originals remain untouched.

## 8. Repository map and engineering baseline

- Current repository map: [README.md](README.md).
- Target domain structure: [REPOSITORY_STRUCTURE.md](<PROJECT DOCS/01_ARCHITECTURE/REPOSITORY_STRUCTURE.md>).
- Engineering standards: [CODING_AND_GIT_STANDARDS.md](<PROJECT DOCS/14_DEVELOPMENT/CODING_AND_GIT_STANDARDS.md>).
- Multi-agent rules: [AI_AGENT_WORK_PROTOCOL.md](AI_AGENT_WORK_PROTOCOL.md).
- Requirements traceability: [TRACE.md](TRACE.md).
- Risks: [RISK_REGISTER.md](<PROJECT DOCS/17_PROJECT_TRACKING/RISK_REGISTER.md>).

STEP 01 established validation tooling and tests. STEP 02 added Kali Live Build/boot configuration (`os/`, `boot/grub`, `boot/plymouth`, `boot/syslinux`) and a prototype ISO in ignored `build/output/`; its VM boot test is not recorded. STEP 03 added the Python standard-library storage subsystem (`storage/kacs_storage/`), persistence templates (`boot/persistence/`), terminal/CLI storage interface, and host unit tests (`tests/storage_step03/`, 42 tests: 41 passed, 1 skipped on Windows symlink privilege). STEP 04 added the installer prototype (`installer/kacs_installer/`) and boot entry; the latest `2026.4-step04-xfce` ISO adds the unbranded Kali XFCE desktop foundation and was boot-tested in QEMU/KVM UEFI. Storage code is not yet installed into the ISO; services/controller, custom KACS shell/rebranding, AI runtime and model artifacts remain absent.

## 9. Documentation authority and conflict handling

1. Root canonical documents: `PROJECT_BRAIN.md`, `PROJECT_STATUS.md`, `IMPORTANT_DECISIONS.md`, `OPEN_QUESTIONS.md`, `AI_AGENT_WORK_PROTOCOL.md`, `TRACE.md`, `CHANGELOG.md`.
2. Detailed specifications in `PROJECT DOCS/`, indexed by `PROJECT DOCS/DOCUMENT_INDEX.md`.
3. `PLAN/` is a frozen pre-STEP-01 archive for provenance. Its legacy ADR numbering and stale statements are not authoritative.

No duplicate canonical files are allowed. Compatibility pointers under `PROJECT DOCS/` are not sources of truth. If active documents conflict, record the conflict in `OPEN_QUESTIONS.md` and request an integrator decision rather than guessing.

## 10. Safety invariants

- All security testing must be authorized and within a defined scope.
- No stealth, evasion, credential theft, destructive automation, or arbitrary-target attack workflows.
- No unattended disk formatting, partition changes, OS overwrites, or EFI/bootloader modifications.
- No unrestricted root agent process or generic privileged shell endpoint.
- No user-facing model-training features.
- No feature may be marked implemented, tested, or complete without reproducible evidence.
