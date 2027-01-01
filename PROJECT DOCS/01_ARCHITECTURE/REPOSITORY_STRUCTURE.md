# Repository Structure

> Status: **target structure accepted for planning** (ADR-020, 2026-12-29; current tree updated after STEP 04). STEP 01 created `scripts/` and `tests/`; STEP 02 created `os/` and `boot/` with real files for the Kali Live Build foundation and boot configuration; STEP 03 created `storage/` with the USB/storage management subsystem and `boot/persistence/` templates; STEP 04 created `installer/kacs_installer/` (custom backend + GTK3 wizard, ADR-021) and integrated it into the live ISO. No placeholder/empty directory farm is committed.

## 1. Current repository (after STEP 04)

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
│   ├── persistence/                # STEP 03 persistence.conf template and notes (not ISO-boot-tested)
│   ├── plymouth/                   # KACS Plymouth theme (static Bootpage-derived splash)
│   └── syslinux/                   # KACS BIOS Syslinux menu and live/failsafe entries
├── installer/
│   ├── README.md                   # installer architecture, CLI usage, safety model, tests, limitations
│   └── kacs_installer/             # STEP 04 custom installer backend + GTK3 wizard (ADR-021)
│       ├── discovery.py, planning.py, partitioner.py, mount.py, base_install.py,
│       ├── system_config.py, bootloader.py, verify.py, engine.py, model.py,
│       ├── validation.py, command_runner.py, install_log.py, errors.py, cli.py
│       └── ui/                     # state.py (GTK-free wizard state) and app.py (GTK3 13-step wizard)
├── storage/
│   ├── __init__.py
│   └── kacs_storage/               # STEP 03 storage library/CLI: models, safety, detection, persistence,
│                                   # fs_safety, host_access, operations, installer_readiness, service, ui, cli
├── os/
│   └── live-build/
│       ├── build-kacs.sh           # pinned upstream + overlay + build + provenance wrapper
│       └── kali-config/
│           └── variant-kacs/       # package lists (incl. kacs-installer), chroot hook, includes (installer
│                                   # launchers/systemd unit/Xwrapper/issue), live-config
├── scripts/
│   ├── validate_repo.py            # repository/document/asset integrity validation
│   ├── vm_boot_test.py             # QEMU/KVM UEFI/BIOS ISO boot-test harness
│   ├── installer_loop_test.py      # STEP 04 Linux loop-device installer integration test
│   └── installer_vm_test.py        # STEP 04 QEMU/OVMF installer VM test harness
└── tests/
    ├── fixtures/
    │   └── asset_manifest.json
    ├── kacs_test_helpers.py        # shared installer test helpers
    ├── storage_step03/             # STEP 03 fake-runner unit tests (detection/modes, host/workspace/safety/CLI)
    │   ├── support.py
    │   ├── test_detection_and_modes.py
    │   └── test_host_workspace_safety.py
    ├── test_installer_backend.py
    ├── test_installer_model_planning.py
    ├── test_installer_ui_state.py
    └── test_repository_integrity.py
```

Ignored `build/` (never committed) holds the isolated WSL2 Kali disk, downloaded official Kali WSL rootfs, build work/output directory, generated ISO, logs, checksums, package manifest, and VM test evidence. `build/output/` contains the STEP 02 and STEP 04 prototype ISOs, their provenance, and STEP 04 VM evidence; STEP 03 built no ISO.

No desktop shell, system services, AI runtime, or installed persistence boot layer exists yet. STEP 03 provides a standard-library storage library/CLI that operates on demand (no daemon); it is not yet installed into the ISO. STEP 04 ships the custom installer on the live ISO and an Install menu entry. Local AI model binaries under `AI MODELS/` are present only as untracked, git-ignored workspace files; they are not part of the repository or the ISO.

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
├── installer/                       # Installer backend + wizard (STEP 04): discovery, planning, partitioning, base install, bootloader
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
| `installer/` | Linux storage/GRUB tools via subprocess, `Assest/` originals (read-only) | Unrelated runtime services; hidden destructive defaults; host-disk operations outside explicit user confirmation |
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

Update this document in the same change set when a domain first appears or its boundary changes. STEP 02 first created `os/` and `boot/`; STEP 03 first created `storage/` and `boot/persistence/`; STEP 04 first created `installer/`; `desktop/`, `services/`, `ai/`, `workspace/`, `apps/`, `catalog/`, and `release/` remain absent until their steps.
