# Repository Structure

> Status: **target structure accepted for planning** (ADR-020, 2026-12-29). STEP 01 created only `scripts/` and `tests/`; domain directories below are created when their first real content lands. No placeholder/empty directory farm is committed.

## 1. Current repository (after STEP 01)

```text
/
├── README.md
├── PROJECT_BRAIN.md
├── PROJECT_STATUS.md
├── IMPORTANT_DECISIONS.md
├── OPEN_QUESTIONS.md
├── AI_AGENT_WORK_PROTOCOL.md
├── TRACE.md
├── CHANGELOG.md
├── .editorconfig
├── .gitattributes
├── .gitignore
├── Assest/                         # existing assets; exact spelling preserved
│   ├── Boot/
│   ├── Wallpaper/
│   ├── banner.jpeg
│   ├── icon.ico
│   └── icon.png
├── PROJECT DOCS/                   # detailed subsystem specifications + records
├── PLAN/                           # frozen pre-STEP-01 historical archive
├── scripts/
│   └── validate_repo.py
└── tests/
    ├── fixtures/
    │   └── asset_manifest.json
    └── test_repository_integrity.py
```

No product source, build system, dependency manifest, OS image, or product test exists yet. Local AI model binaries under `AI MODELS/` are present only as untracked, git-ignored workspace files; they are not part of the repository.

## 2. Target repository structure

Each top-level domain has one owner and one responsibility. A domain may be split further only when real code requires it.

```text
/
├── README.md, PROJECT_*.md, ...     # canonical project context (see root README)
├── os/                              # OS build system
│   ├── live-build/                  # Kali Live Build configuration: package lists, hooks, includes, build wrapper/config
│   └── image/                       # Root-filesystem overlay, /etc/skel, system defaults, branding install inputs
├── boot/                            # Boot configuration
│   ├── grub/                        # GRUB2 config, theme, fonts, menu entries, boot artwork references
│   ├── plymouth/                    # Plymouth script/theme and derived boot-splash assets
│   └── persistence/                 # initramfs/persistence hooks, kernel cmdline fragments, unlock configuration
├── desktop/                         # Desktop shell and session integration
│   ├── shell/                       # Tauri 2 + React + TypeScript + Vite UI application and its Rust host code
│   └── session/                     # XFCE/session configuration, panel/dock integration, theme, notifications, autostart
├── services/                        # System services and the privileged boundary
│   ├── system-controller/           # Rust restricted privileged controller (typed API, authz, validation, audit)
│   └── systemd/                     # Unit files, sandboxing settings, tmpfiles/sysusers, service helpers
├── ai/                              # AI runtime and model artifacts
│   ├── runtime/                     # Python 3 agent runtime (asyncio/FastAPI/Pydantic), policy, tools, events
│   ├── models/                      # Model manifests, hashes, licenses, runtime configs; WEIGHTS ARE NOT COMMITTED
│   └── pipeline/                    # External maintainer-only model evaluation/training configs; never installed in OS image
├── workspace/                       # Security research workspace: projects, scope, evidence, findings, reports
├── apps/                            # Default/optional application integration and packaging metadata
├── catalog/                         # Validated Kali tool/package catalog data, schemas, manifests
├── storage/                         # Host-workspace contracts, storage helpers, mount/confinement implementation
├── release/                         # Release configuration: manifests, checksums, signing, SBOM inputs, image metadata
├── Assest/                          # Existing original assets (spelling preserved; no silent rename)
├── scripts/                         # Repository automation and validators
├── tests/                           # Automated tests
│   ├── unit/
│   ├── integration/
│   ├── system/
│   ├── security/
│   └── fixtures/
├── PROJECT DOCS/                    # Detailed specifications and project records
└── PLAN/                            # Frozen historical planning archive (do not expand)
```

### Domain rules

| Domain | May depend on | Must not own |
|---|---|---|
| `os/` | build tooling, `boot/` inputs, `Assest/` references, `apps/` package manifests | Runtime agent logic or privileged controller code |
| `boot/` | `Assest/` sources via build-derived outputs | Desktop UI or model runtime |
| `desktop/` | Versioned local APIs/events from services/agent | Root execution, direct disk/network administration, security-policy decisions |
| `services/` | System libraries, narrow shared contracts | Agent planning/model calls, personal browser state |
| `ai/runtime/` | Unprivileged tool handlers, controller client API, model runtime API | Privileged implementation, model weights in Git, training UI |
| `ai/models/` | Manifests/checksums/configs | Large weights in Git; teacher models in shipped image |
| `ai/pipeline/` | External build/eval tooling | Anything installed in the KACS OS image |
| `workspace/` | Local APIs/storage contracts, agent events | Privileged system modification |
| `apps/` | Packaging resources/catalog metadata | Duplicated KACS core implementations |
| `catalog/` | Pinned repository metadata tooling | Install execution without Package Center authorization |
| `storage/` | Services/controller interfaces | Writes outside the approved `KACS/` workspace |
| `release/` | Build outputs/hashes/signing tools provided by release environment | Secrets, private keys, or model weights in Git |

## 3. Placement rules

- **OS assembly** belongs in `os/`. **Boot-time configuration** belongs in `boot/` even though the build copies it into the image.
- **Unprivileged AI orchestration** belongs in `ai/runtime/`. **Privileged operations** belong in `services/system-controller/`; the agent calls a versioned client, never root directly.
- **Model weights or quantized artifacts** are never committed to Git. Store manifests, expected hashes, licenses, and download/conversion instructions in `ai/models/`; actual weights live in approved build/release storage or an approved host workspace.
- **External training/evaluation pipeline** code lives in `ai/pipeline/` and is explicitly excluded from the OS image.
- **Research data/evidence** belongs to user projects/workspace, not repository test fixtures. Use synthetic fixtures only.
- **Derived assets** (for example resized boot art, converted PNGs, theme crops) go to a clearly named derived/build location or a new file approved by the design owner; never overwrite originals under `Assest/`.
- **Tests** mirror the domain and trust boundary they verify. Security-sensitive tests are not optional extras.

## 4. Creation rule

A new directory is created only when:

1. It has an assigned purpose and owner in this document.
2. At least one real file (not just `.gitkeep`) lands in it.
3. Its dependency boundary and tests (if code) are clear.

Update this document in the same change set when a domain first appears or its boundary changes. Do not create speculative directory trees in advance.
