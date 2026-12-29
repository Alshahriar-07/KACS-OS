# KACS OS — Project Plan

**Kali Agentic Cyber Security OS**  
*Think. Discover. Analyze. Secure.*

KACS OS is a planned, portable, AI-native cybersecurity research operating system built on Kali Linux. It is intended for authorized security research, defensive analysis, learning labs, and explicitly scoped bug-bounty work.

> **Planning status:** This archive is a product and engineering specification. It is not an implementation, tested ISO, or guarantee of hardware compatibility. All items are classified as planned until validated.

## Core direction

- Bootable USB operating system with Live/Persistent and Install options.
- Kali Linux foundation and curated Kali tool catalog.
- Custom desktop/workstation experience, not merely a dashboard.
- Local AI agent with Lite and Pro model profiles.
- Brave as primary browser; DuckDuckGo as default search engine. Google is not a default dependency.
- Host storage integration through an explicitly approved `KACS/` workspace, without modifying host operating-system files.
- Safe installer design with explicit partition preview and confirmation.
- User-visible activity, scoped permissions, audit trail, and approval gates.

## Existing project assets

The current project assets are located at the repository root in `assest/` (spelling preserved from the current project):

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

Use these exact paths until an intentional rename to `assets/` is approved. Do not replace or reinterpret existing artwork without approval.

## Documentation map

- `PRODUCT/` — vision, requirements, feature matrix, workflows.
- `OS/` — Kali base, boot, live mode, persistence, installer, updates.
- `DESKTOP/` and `DESIGN/` — shell and visual system.
- `AI/` — runtime and agent architecture (no in-OS model training feature).
- `AI_MODEL_DEVELOPMENT/` — internal release-pipeline model development only.
- `SYSTEM_CORE/`, `STORAGE/`, `NETWORK/`, `SECURITY/` — system services and safeguards.
- `KALI_TOOLS/`, `PACKAGE_CENTER/`, `SECURITY_WORKSPACE/` — tool catalog and authorized research workflows.
- `APPLICATIONS/`, `HARDWARE/`, `TESTING/`, `DEVELOPMENT/`, `RELEASE/` — implementation and release planning.

## Status vocabulary

`PLANNED` · `RESEARCH` · `DESIGNED` · `IN DEVELOPMENT` · `IMPLEMENTED` · `TESTING` · `COMPLETED` · `DEFERRED`

No feature should be marked implemented or completed without reproducible evidence.
