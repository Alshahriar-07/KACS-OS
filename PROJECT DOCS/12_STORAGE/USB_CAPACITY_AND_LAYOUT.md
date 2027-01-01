# USB Capacity and Layout

The proposed 20 GB OS + 8 GB persistence on nominal 32 GB USB is not approved because it conflicts with the requested additional 10 GB free space and leaves insufficient overhead (ADR-018).

Measure the actual image, both model artifacts, EFI/boot partitions, filesystem overhead, and persistence needs. A 64 GB drive is a more realistic candidate if models and persistence are included, but final sizing must be based on measured artifacts.

## STEP 03 layout validation (`storage/kacs_storage/config.py`)

Defaults:

- Main OS allocation: 20 GB
- Persistence allocation: 8 GB
- Reserve: 10 GB
- Minimum overhead/reserve: max(1 GB, 5% of actual capacity)

Environment overrides:

- `KACS_OS_ALLOCATION_GB`
- `KACS_PERSISTENCE_ALLOCATION_GB`
- `KACS_STORAGE_RESERVE_GB`
- `KACS_STORAGE_RESERVE_PERCENT`
- `KACS_STORAGE_OVERHEAD_GB`

Validation compares required total (OS + persistence + reserve + overhead) against **actual reported capacity**:

- Nominal 32 GB (32,000,000,000 bytes): default layout requires ~39.6 GB → **REJECTED**, with an explicit ADR-018 reason.
- 64 GB (64,000,000,000 bytes): default layout requires ~41.2 GB → **VALID**.
- Configurable example (10 GB OS + 5 GB persistence + 2 GB reserve) validates on 32 GB.
- A capacity smaller than the required total (for example 39 GB) is rejected even if labelled 64 GB.

CLI example:

```text
python -m storage.kacs_storage capacity-check --capacity 32G
python -m storage.kacs_storage --json capacity-check --device /dev/sdb
```

STEP 03 does **not** partition, format, or resize any USB device. Creating the partition layout remains STEP 04 installer work with explicit preview and confirmation. Booting a layout with persistence has not been verified (no ISO built in STEP 03).

## Persistence scope

Only critical configurations belong on USB persistence (see [FILESYSTEM_AND_PERSISTENCE.md](../02_OS_CORE/FILESYSTEM_AND_PERSISTENCE.md)): home/user preferences, NetworkManager/VPN/SSH configuration, and `/etc/kacs`. Expandable data (models, applications, cache, projects, downloads) belongs on internal storage through the KACS Workspace.
