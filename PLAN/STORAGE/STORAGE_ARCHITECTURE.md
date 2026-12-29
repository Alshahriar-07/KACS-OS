# Storage Architecture

## Storage domains
1. USB OS image — system base.
2. USB persistence — selected user configuration and critical data.
3. Host KACS workspace — optional large data area.
4. Model storage — large model artifacts, preferably host workspace when approved.
5. Temporary cache — disposable and size-limited.

## Proposed host workspace
```text
KACS/
├── apps/
│   ├── installed/
│   └── app-data/
├── cache/
│   ├── package-cache/
│   ├── browser-cache/
│   └── temporary/
├── ai/
│   ├── models/
│   │   ├── lite/
│   │   └── pro/
│   └── inference-cache/
├── development/
│   ├── python/
│   ├── node/
│   └── rust/
├── projects/
├── evidence/
├── downloads/
└── logs/
```

## Safety rules
- Never create this folder without user consent.
- First-run setup asks the user to select a supported partition and approve creation.
- Host partitions are read-only by default.
- Writes are confined to the dedicated `KACS/` directory after filesystem-state validation.
- If a Windows volume is hibernated, dirty, or inconsistent, keep it read-only.
- Never write to host EFI, bootloader, OS, or personal directories outside KACS.
- If host workspace is unavailable, use approved USB persistence or a temporary session.
- Enforce path confinement and reject symlink/path traversal escapes.
