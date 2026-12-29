# KACS OS — PROJECT BRAIN

> Central project context. Read this before making any project change.

## Identity
**KACS OS** means **Kali Agentic Cyber Security OS**. It is planned as a portable, AI-native cybersecurity research operating system built on Kali Linux. Product direction: a real OS/workstation experience, not a dashboard that merely imitates an OS.

**Tagline:** Think. Discover. Analyze. Secure.

## Product vision
Provide a coherent environment for authorized cybersecurity research, defensive analysis, learning labs, and explicitly scoped bug-bounty work. Combine a Kali-based system, a purpose-built desktop, local AI assistance, curated tools, and project/evidence management.

## Confirmed product decisions
- Kali Linux is the intended OS foundation.
- USB boot should offer **Live / Persistent Use** and **Install KACS OS**.
- Installer must protect existing operating systems and user data; no silent formatting, repartitioning, overwriting, or bootloader changes.
- Brave is the primary browser; DuckDuckGo is the default search engine. Google is not a default dependency.
- Host internal storage integration is opt-in and limited to an approved `KACS/` directory.
- Host partitions are read-only by default. Writes are confined to the approved KACS directory after validation.
- Lite and Pro local model profiles are planned.
- Model training happens outside KACS OS in the development/release pipeline. There is no in-OS Training Lab or dataset manager.
- The AI model is not a security boundary and must never receive unrestricted root access.
- Agent actions must be observable, auditable, interruptible, permissioned, and scope-aware.
- Kali tools are split into a small preinstalled set and optional packages.
- Preserve current asset paths exactly until a deliberate migration is approved.

## Existing assets — current repository root
```text
assest/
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
└── icon.png
```
The directory is currently spelled `assest`. Do not silently rename it or move/replace files. `icon.png` is the current wolf-mark identity reference with white, dark navy, cyan, teal, and blue elements.

## Architecture direction — candidates, not implementation claims
- OS: Kali Linux + Kali Live Build; Linux kernel; GRUB2; systemd; SquashFS/OverlayFS live image; ext4 persistence; optional LUKS2.
- Desktop: evaluate XFCE as a stable base and integrate a custom KACS shell. Tauri 2 + React + TypeScript + Vite + Rust are candidate technologies. A Tauri window alone is not a complete desktop environment.
- AI: Python 3, asyncio, FastAPI, Pydantic, local inference runtime after model compatibility validation, SQLite, typed event stream.
- Privileged operations: separate Rust system-controller service exposing narrow typed APIs over authenticated local IPC. Agent runtime remains unprivileged.
- Browser automation: Playwright with an isolated agent-owned profile; never silently reuse personal browser cookies.
- Network: NetworkManager, nftables, WireGuard/OpenVPN client configuration, DNS and proxy management.

## AI models
Two student model profiles are planned:
- Lite: Qwen3.5 2B family candidate.
- Pro: Qwen3.5 4B family candidate.
Exact model revisions, licenses, architecture, tokenizer, quantization, runtime compatibility, and hardware performance are unverified release blockers. Do not assume GGUF/llama.cpp compatibility from the model name.

## Storage direction
Optional host workspace:
```text
KACS/
├── apps/{installed,app-data}/
├── cache/{package-cache,browser-cache,temporary}/
├── ai/{models/{lite,pro},inference-cache}/
├── development/{python,node,rust}/
├── projects/
├── evidence/
├── downloads/
└── logs/
```
Never create it without user consent. If host volume is hibernated, dirty, inconsistent, or unsupported, keep it read-only. Never write outside the approved directory.

## USB capacity warning
A proposed 20 GB OS + 8 GB persistence allocation on a nominal 32 GB USB conflicts with the additional goal of 10 GB free space and leaves inadequate overhead. Do not freeze this layout. Measure the image and evaluate a larger drive (64 GB is a candidate).

## Safety boundary
KACS is for authorized research and defense. Enforce target scope and permission levels deterministically. Do not provide stealth, evasion, credential theft, destructive automation, or arbitrary-target attack workflows.

## Documentation authority
Use `IMPORTANT_DECISIONS.md`, subsystem specifications, and `PROJECT_STATUS.md` to resolve project questions. If documents conflict, do not guess: record the conflict in `OPEN_QUESTIONS.md` and request an integrator decision.
