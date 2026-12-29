# Architecture Validation — STEP 01

> Assessment date: 2026-12-29 · Scope: documentation and upstream-source review only.
>
> No ISO was built, no installer or partition operation was run, no OS package was installed, no model was downloaded, and no runtime prototype was executed. Statements below distinguish what upstream documentation confirms from what KACS must still prove locally. Candidate technologies remain candidates until validated.

## 1. Purpose

Validate the proposed KACS OS technology direction for compatibility, identify technical risks, and separate:

- **Confirmed product decisions** (accepted direction; see [IMPORTANT_DECISIONS.md](../../IMPORTANT_DECISIONS.md)).
- **Upstream-confirmed facts** (documented by the upstream project as of the assessment date).
- **Unverified candidates** (plausible, but require a KACS prototype).
- **Unresolved decisions** (recorded in [OPEN_QUESTIONS.md](../../OPEN_QUESTIONS.md)).

## 1.1 Required classification (STEP 01)

Use exactly three classifications for architecture disposition:

- **CONFIRMED** — explicit accepted product decisions (see [IMPORTANT_DECISIONS.md](../../IMPORTANT_DECISIONS.md)). Confirmed direction is not proof of implementation.
- **PROPOSED** — current technical direction that still needs a KACS prototype before it is accepted as an implementation decision.
- **UNRESOLVED** — requires prototype, research, or measurement before a direction can be chosen.

These classifications do not convert upstream research findings into implementation claims. No KACS prototype was built or run in STEP 01.

| Area | Classification | Rationale / what is still required to advance |
|---|---|---|
| Kali Live Build feasibility | **UNRESOLVED** | `kali-live`/live-build is the candidate build path, but no clean Kali build host exists, no snapshot is pinned, and no reference image was built (OQ-001). |
| Secure Boot limitation (stock Kali) | **CONFIRMED** | Upstream Kali documents that the stock kernel is not signed for Secure Boot and instructs users to disable Secure Boot. This is a documented upstream constraint, not a KACS implementation claim. |
| Secure Boot support scope | **UNRESOLVED** | No signed boot chain exists and no decision has been made to build one (OQ-004). KACS must not claim Secure Boot support. |
| Tauri/WebKitGTK Linux dependencies | **PROPOSED** | Tauri v2 documents WebKitGTK 4.1, GTK 3, librsvg, Rust, and Node prerequisites. Package availability on the pinned Kali snapshot and behavior on target GPUs (X11/Wayland) are untested. |
| XFCE and custom desktop-shell integration | **PROPOSED** | XFCE is Kali's default desktop and a reasonable base candidate. Which session, panel/dock, window-manager, tray, and lock-screen pieces KACS replaces versus configures is undecided (OQ-006). |
| Debian Installer versus Calamares | **UNRESOLVED** | No installer is selected. Stock Kali builds Live and Installer images with separate pipelines; launching a safe install path from one live image requires a disposable-disk prototype (OQ-002). |
| Dual-boot safety requirement | **CONFIRMED** | ADR-004 requires installation to protect existing operating systems and personal files; silent formatting, repartitioning, or bootloader changes are prohibited. |
| Dual-boot installer implementation | **UNRESOLVED** | No installer, partition preview, confirmation flow, or disposable-disk test matrix exists yet (OQ-002). |
| Qwen3.5 model compatibility and artifact pinning | **UNRESOLVED** | Official Qwen3.5-2B/4B repositories exist (Apache-2.0, multimodal hybrid, 262,144-token native context), but no exact revision, conversion/quantization artifact, hash, license notice, context budget, or memory fit is approved (OQ-010 to OQ-012, OQ-021). |
| llama.cpp compatibility | **PROPOSED** | Upstream merged Qwen3.5-series support (PR #19468, 2026-02-10) with later fixes. Runtime compatibility is version-sensitive; a pinned commit and measured test on a KACS-produced GGUF are required. |
| ISO storage constraints | **UNRESOLVED** | No ISO exists. Image size, model packaging (bundled, downloaded, or both), EFI/boot overhead, filesystem overhead, persistence growth, and update headroom must be measured (OQ-011). |
| 32 GB USB layout (20 GB OS + 8 GB persistence) | **CONFIRMED** | ADR-018 rejects this layout on a nominal 32 GB USB; do not freeze a partition layout from nominal capacity. |
| Final USB capacity (32 GB versus 64 GB) and partition layout | **UNRESOLVED** | 64 GB is a candidate only. Final media and layout depend on measured image, model artifacts, persistence, and free-space headroom (OQ-011). |

## 2. Validation summary

| Area | Candidate direction | What the STEP 01 review found | Risk / remaining proof | Disposition |
|---|---|---|---|---|
| OS foundation | Kali Linux, pinned snapshot | Kali is an amd64-oriented Debian-derived rolling distribution. Current Kali documentation and release material cover the 2026.x releases. | Rolling repositories drift; the exact snapshot, repository components, build host, and package set are not pinned. Current workspace host is Windows and no Kali build environment has been verified. | **Candidate confirmed by upstream; pin missing (OQ-001)** |
| Image build | Kali Live Build | Official Kali documentation says Live images are built with Debian `live-build` through the `kali-live` build-scripts repository. Installer images are built separately through `kali-installer` (`simple-cdd` / `debian-cd` / Debian Installer). | KACS needs one user-facing image offering Live/Persistent **and** Install. That is not the stock two-pipeline split; integrating an installer into the live image needs a prototype. Build reproducibility and clean-build environment are unproven. | **Candidate; architecture integration open (OQ-001, OQ-002)** |
| Bootloader / firmware | GRUB2, UEFI, optionally legacy BIOS | GRUB2 is the standard candidate for a Kali-derived live image. Kali installation documentation says Secure Boot must be disabled because the Kali kernel is not signed for Secure Boot. | Secure Boot support is not available from the stock chain. Legacy BIOS support and hybrid ISO behavior are unverified. Boot artwork must be converted/derived without altering originals. | **UEFI/GRUB candidate; Secure Boot and legacy scope open (OQ-004, OQ-005)** |
| Live filesystem | SquashFS base + OverlayFS | This is the standard live-image model implied by Kali Live and its persistence documentation. | Overlay growth, copy-up whiteouts, full persistence, corruption recovery, and update interaction need tests. | **Candidate; requires prototype** |
| Persistence | ext4 optionally inside LUKS2 | Kali documents persistent partitions and LUKS-encrypted persistence; its encrypted-persistence guide uses a LUKS container, ext4 filesystem, and `persistence.conf` with `/ union`. | `/ union` persists changes across the root filesystem, not a selective whitelist. Encryption parameters, key/recovery, size limits, failed unlock, dirty shutdown, and backup are undefined. | **Mechanism exists upstream; KACS policy open (OQ-003)** |
| Installer / dual boot | Debian Installer or Calamares | Debian Installer belongs to the separate Kali Installer-Image pipeline. Calamares is a distribution-independent installer with partition modules, but its automated "alongside" and "erase disk" paths can alter existing data and must not be exposed as unsafe defaults. | Installing from a KACS live image while protecting existing OS/data is the highest-consequence workflow in the project. No installer is selected. KACS-specific validation and UI cannot be assumed from stock options. | **Unresolved; prototype and disposable-disk matrix required (OQ-002)** |
| Desktop base | XFCE | XFCE is Kali's default desktop and live-build supports an XFCE variant; `kali-desktop-xfce` exists. | Custom KACS shell integration, panel/dock replacement, Tauri windows, accessibility, and session lifecycle are not covered by "XFCE is default." | **Reasonable base candidate; integration open (OQ-006)** |
| Desktop shell | Tauri 2, React, TypeScript, Vite, Rust | Tauri v2 documents Linux prerequisites including WebKitGTK 4.1 development/runtime packages, GTK 3, librsvg, and related libraries, plus Rust and Node.js for development. It supports arbitrary frontend frameworks. | Tauri is an application shell, not a window manager, panel, lock screen, or complete session. Kali rolling package availability and WebKitGTK behavior on target GPUs/drivers (X11 vs Wayland) must be tested. Webview compromise must not cross the privilege boundary. | **Candidate; UI/session integration prototype required (OQ-006)** |
| Privileged boundary | Rust controller + authenticated local IPC + OS authorization (D-Bus/Polkit/capabilities/sandboxing as suitable) | These are standard Linux mechanisms and fit least-privilege goals, but no KACS API, peer-authentication scheme, or transport has been designed. | Polkit/D-Bus do not automatically bind approvals to exact tool arguments, cancellation, or agent-originated requests. A generic privileged method would recreate a root shell. Need threat model and schema-first prototype. | **Candidate; design unresolved (OQ-009)** |
| Agent runtime | Python 3, asyncio, FastAPI, Pydantic | Mainstream stack; supports typed request/response models, async supervision, and local APIs. Exact Python/dependency versions on the pinned Kali snapshot are unverified. | Must stay unprivileged and outside the privileged controller. Need process isolation, dependency pinning, cancellation/timeout semantics, and bounded resource use. | **Candidate; needs prototype** |
| Local state/events | SQLite + typed event stream | Suitable for local task/project state; WAL and single-writer patterns are well known. SSE/WebSocket transport not selected. | Concurrent writes, migrations, corruption handling, audit tamper resistance, and encryption at rest are unresolved. Secret values must not be stored in ordinary SQLite fields. | **Candidate; data/audit design open (OQ-016)** |
| Inference | llama.cpp-compatible runtime, Lite/Pro | Official Qwen3.5-2B and Qwen3.5-4B cards exist under Apache-2.0, describe multimodal hybrid models, and state 262,144-token native context. Upstream llama.cpp merged Qwen3.5 support (PR #19468, February 2026), and later fixes show active evolution. Official Qwen cards emphasize vLLM/SGLang/KTransformers/Transformers and do not present GGUF as the official distribution. | Runtime support is version-sensitive. Official weights are not official GGUF artifacts. Conversion/quantization provenance, hashes, license notices, memory/performance, context limits, and 8 GB feasibility are unproven. | **Plausible candidate; artifacts unverified (OQ-010 to OQ-012, OQ-021)** |
| Browser automation | Playwright, isolated profile | Playwright can control Chromium-based browsers with separate profiles. | Playwright is not Brave and must not attach to personal Brave state. Browser-level allowlists can be bypassed by subresources/redirects if not reinforced at the network layer. Browser binary supply chain and updates need control. | **Candidate; isolation/scope design required (OQ-008)** |
| Host workspace | Opt-in `KACS/` directory on host storage | Requirement is clear; normal mount flags alone do not express "read-only everywhere except one subdirectory." Filesystem semantics differ on NTFS/exFAT and Windows hibernation/dirty state. | The enforcement mechanism must be designed before implementation. Application-level path checks alone do not confine other processes or recover from symlink/reparse-point races. | **Requirement accepted; mechanism unresolved (OQ-007)** |
| Network/VPN | NetworkManager, nftables, DNS/proxy, WireGuard/OpenVPN clients | Standard Linux components; KACS provides client configuration/status only. | No default VPN service or kill switch can be claimed without verification. Scope enforcement for tools remains unsolved. | **Candidate; open (OQ-008)** |
| Packaging/catalog | Preinstalled + optional Kali packages | Aligns with Kali metapackage/package ecosystem and keeps image size manageable. | Research tool names are not package names. Pinned-repository validation, licenses, sizes, and install/rollback semantics are missing. | **Accepted distribution model; catalog unvalidated (OQ-014)** |

## 3. Key technical findings

### 3.1 One image, two upstream Kali image pipelines

Kali's current build documentation describes separate build-scripts repositories: `kali-live` produces Live images with `live-build`; `kali-installer` produces Installer images with `simple-cdd`/`debian-cd`/Debian Installer. KACS requires the boot menu to offer Live/Persistent Use and Install KACS OS. Therefore KACS cannot assume the stock Installer Image pipeline automatically satisfies ADR-003 and ADR-004. The project must prototype how installation is launched from the live environment (Calamares is an existing candidate) and how partition changes are previewed, confirmed, validated, logged, and tested on disposable disks.

### 3.2 Persistence is not a backup and full-root overlay is too broad by default

Kali's encrypted-persistence guide demonstrates a LUKS-encrypted partition, ext4 filesystem, and `/ union` persistence configuration. That is a useful reference, but KACS requirements are stricter: least privilege, bounded storage, secret hygiene, portable USB behavior, and recovery from failed unlock or unclean shutdown. The project must decide what paths persist, whether full-root overlay is acceptable, how overlay/persistence size is bounded and surfaced, whether LUKS2 parameters are mandatory, how keys/recovery work, and how persistence interacts with future updates. None of these should be inferred from the upstream example.

### 3.3 Secure Boot is outside the stock Kali chain

Kali's installation guidance tells users to disable Secure Boot because the distribution kernel is not signed for Secure Boot validation. KACS must not claim Secure Boot support unless it ships and validates a signed boot chain. Recommended planning position: treat Secure Boot as unsupported (documented clearly) unless the product owner explicitly expands scope and funds the signing chain work (OQ-004).

### 3.4 Host-write confinement needs a real mechanism

"Mount read-only by default and allow writes only in `KACS/`" is easy to state and hard to enforce. If a host partition is remounted read-write, every process that can reach that mount can write outside `KACS/`. If the whole partition is read-only, the approved subdirectory is also read-only unless a separate mechanism exposes it writable. Application checks alone do not prevent symlink/reparse-point races or other processes. A design spike is required before any host-write code is written. It must cover filesystem support, path canonicalization, mount namespace/service isolation, dirty/hibernated NTFS detection, and tests proving no write path escapes `KACS/`.

### 3.5 Scope enforcement for general Kali tools remains unsolved

Typed KACS tools can validate target arguments against project scope. Many Kali tools accept flexible syntax, resolve hostnames independently, follow redirects, or send traffic to third parties/CDNs. A prompt instruction is not enforcement. Before implementing agent tool execution, KACS needs a deterministic execution model (for example, a fixed tool allowlist with structured argv, disposable network namespaces/egress policy, and DNS-aware controls) and tests for scope escape. The project must accept that some tools cannot be safely automated under a simple domain/IP allowlist.

### 3.6 Model direction is plausible, artifact pipeline is not settled

The STEP 01 upstream check changes the risk picture from "does this model family exist?" to "which exact artifact and runtime can KACS ship and support?"

- Official repos `Qwen/Qwen3.5-2B` and `Qwen/Qwen3.5-4B` exist and are marked Apache-2.0 on Hugging Face as of 2026-12-29. Both are described as causal language models with a vision encoder and hybrid architecture, with 262,144-token native context.
- `llama.cpp` merged Qwen3.5-series support in PR #19468 (merged 2026-02-10), followed by fixes. That makes llama.cpp a plausible candidate for text inference after testing, not a guaranteed release runtime.
- Official Qwen cards recommend serving stacks such as vLLM/SGLang/KTransformers/Transformers and link to community quantizations rather than publishing official GGUF files. A KACS GGUF must come from a reproducible KACS-owned or fully documented conversion with source revision, conversion tool commit, quantization method, hashes, and license/notice review.
- Native 262k context is not a practical default on an 8–16 GB laptop. KACS must choose a measured context budget and memory policy, including behavior when the model cannot fit.
- Pro on an 8 GB RAM target is high risk when desktop, browser, and OS memory are included. Treat 8 GB as unverified until benchmarks show which profile/context fits; do not promise both profiles on minimum hardware.

### 3.7 Tauri is an application container, not the desktop

Tauri v2's Linux prerequisites are satisfiable in principle on a Debian-derived base (WebKitGTK 4.1, GTK 3, librsvg, Rust, Node), but KACS still needs a session, window manager, panel/dock, launcher, notifications, lock screen, and accessibility story. XFCE already provides those pieces; the lowest-risk path is likely to keep XFCE session components and integrate KACS surfaces incrementally, proving WebKitGTK/GPU behavior on target hardware. This is a recommendation for prototyping, not an accepted architecture change.

### 3.8 Generic "dashboard" risks

The custom desktop is not a reason to duplicate OS settings or expose privileged operations through a webview. UI surfaces should call narrow local APIs, render verified state, and clearly distinguish proposed vs executed actions. The architecture must keep privileged actions behind the controller and auditable events.

## 4. Recommended validation order (not implementation)

1. **Build-environment feasibility (STEP 02):** choose a clean Kali/Debian build environment and pin a Kali snapshot; build an unmodified reference live image; record exact inputs and hashes. Do not add KACS customization yet.
2. **Boot and installer spike:** confirm GRUB UEFI boot (and BIOS only if in scope), live session, and evaluate a minimal install path on disposable virtual disks. Resolve OQ-002/OQ-004/OQ-005 before promising installer behavior.
3. **Persistence spike:** measure overlay/persistence growth and test encrypted persistence, failed unlock, full volume, unclean shutdown, and recovery. Resolve OQ-003 before building storage features.
4. **Host workspace spike:** prove the confinement mechanism on disposable NTFS/exFAT/ext4 test images, including adversarial paths. Resolve OQ-007 before any host-write code.
5. **Desktop spike:** prove XFCE session + one Tauri webview + theme/asset pipeline on target GPU/X11. Resolve OQ-006 before shell UI design.
6. **Controller/agent spike:** schema-first narrow controller API, peer authentication, policy tests, cancellation, and audit trail. Resolve OQ-009 before agent tools execute anything privileged.
7. **Model spike:** pin model revision, produce/verify a reproducible GGUF, pin llama.cpp commit, benchmark CPU/GPU memory and speed on target hardware, and check license/notices. Resolve OQ-010 to OQ-012 before packaging or claiming Lite/Pro behavior.
8. **Size/layout review:** measure ISO, both model artifacts (if bundled), persistence, updates, and free space; only then revisit USB capacity (OQ-011).

## 5. Sources reviewed (accessed 2026-12-29)

- Kali Linux — Creating A Custom Kali ISO (Live vs Installer image build pipelines, live-build, XFCE default, QEMU UEFI/BIOS testing): <https://www.kali.org/docs/development/live-build-a-custom-kali-iso/>
- Kali Linux — Adding Encrypted Persistence to a Kali Linux Live USB Drive (LUKS container, ext4, `persistence.conf`): <https://www.kali.org/docs/usb/usb-persistence-encryption/>
- Kali Linux — Installing Kali Linux (amd64 support, Secure Boot disabled because kernel is unsigned, installer flow): <https://www.kali.org/docs/installation/hard-disk-install/>
- Kali Linux — Which Image Should I Download? (Live vs Installer image roles, XFCE default): <https://www.kali.org/docs/introduction/what-image-to-download>
- Calamares — Partition documentation (automated vs manual partition options and risks): <https://calamares.io/docs/partitions/>
- Tauri v2 — Prerequisites (Linux dependencies, Rust, Node.js): <https://v2.tauri.app/start/prerequisites/>
- Qwen — Qwen3.5-2B model card (Apache-2.0, multimodal/hybrid architecture, 262,144 native context, serving guidance): <https://huggingface.co/Qwen/Qwen3.5-2B>
- Qwen — Qwen3.5-4B model card (Apache-2.0, multimodal/hybrid architecture, 262,144 native context): <https://huggingface.co/Qwen/Qwen3.5-4B>
- llama.cpp — PR #19468 "support qwen3.5 series" (merged 2026-02-10): <https://github.com/ggml-org/llama.cpp/pull/19468>

## 6. What STEP 01 did not verify

- No build, boot, persistence, installer, Tauri, XFCE, Playwright, SQLite, D-Bus/Polkit, or llama.cpp experiment was executed.
- No Kali package name, package license, package size, or repository availability was checked against a pinned Kali snapshot.
- No model weights were downloaded, converted, benchmarked, or license-audited beyond the official model-card metadata.
- No statement here is a release approval or a guarantee of hardware compatibility.
