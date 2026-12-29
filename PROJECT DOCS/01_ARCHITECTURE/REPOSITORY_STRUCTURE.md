# Repository Structure

> Status: **target structure accepted for planning** (ADR-020, 2026-12-29; current tree updated after STEP 02). STEP 01 created `scripts/` and `tests/`; STEP 02 created `os/` and `boot/` with real files for the Kali Live Build foundation and boot configuration. No placeholder/empty directory farm is committed.

## 1. Current repository (after STEP 02)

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
├── LICENSE                         # Apache-2.0 text preserved byte-for-byte from LICENCE
├── .editorconfig
├── .gitattributes
├── .gitignore
├── Assest/                         # existing original assets; exact spelling preserved
│   ├── Boot/
│   ├── Wallpaper/
│   ├── banner.jpeg
│   ├── icon.ico
│   └── icon.png
├── PROJECT DOCS/                   # detailed subsystem specifications + records
├── PLAN/                           # frozen pre-STEP-01 historical archive
├── boot/
│   ├── grub/                       # KACS GRUB config, theme and fallback theme (UEFI live menu)
│   ├── plymouth/                   # KACS Plymouth theme (static Bootpage-derived splash)
│   └── syslinux/                   # KACS BIOS Syslinux menu and live/failsafe entries
├── os/
│   └── live-build/
│       ├── build-kacs.sh           # pinned upstream + overlay + build + provenance wrapper
│       └── kali-config/
│           └── variant-kacs/       # package lists, chroot hook, includes, live-config/issue
├── scripts/
│   ├── validate_repo.py            # repository/document/asset integrity validation
│   └── vm_boot_test.py             # QEMU/KVM UEFI/BIOS ISO boot-test harness
└── tests/
    ├── fixtures/
    │   └── asset_manifest.json
    └── test_repository_integrity.py
```

Ignored `build/` (never committed) holds the isolated WSL2 Kali disk, downloaded official Kali WSL rootfs, build work/output directory, generated ISO, logs, checksums, package manifest, and VM test evidence. `build/output/` contains the STEP 02 prototype ISO and its provenance.

No desktop shell, application services, AI runtime, installer, persistence layer, or product test suite exists yet. Local AI model binaries under `AI MODELS/` are present only as untracked, git-ignored workspace files; they are not part of the repository or the ISO.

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
│   ├── syslinux/                    # BIOS Syslinux menu and live/failsafe entries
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
- **Derived assets** (for example resized boot art, converted PNGs, theme crops) go to a clearly named derived/build location or a new file approved by the design owner; never overwrite originals under `Assest/`. The STEP 02 build script creates derived PNGs only in the temporary WSL build tree/ISO.
- **Tests** mirror the domain and trust boundary they verify. Security-sensitive tests are not optional extras. Boot validation evidence and generated ISOs stay in ignored `build/output/`; repository tests verify source/config integrity and record the executed evidence in documentation.

## 4. Creation rule

A new directory is created only when:

1. It has an assigned purpose and owner in this document.
2. At least one real file (not just `.gitkeep`) lands in it.
3. Its dependency boundary and tests (if code) are clear.

Update this document in the same change set when a domain first appears or its boundary changes. STEP 02 is the first change set to create `os/` and `boot/`; `desktop/`, `services/`, `ai/`, `workspace/`, `apps/`, `catalog/`, `storage/`, and `release/` remain absent until their steps.
