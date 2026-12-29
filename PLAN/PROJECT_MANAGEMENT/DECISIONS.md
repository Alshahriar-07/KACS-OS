# Architecture Decision Records

## ADR-001 — Kali foundation
**Decision:** Kali Linux is the intended base.  
**Status:** Planned.  
**Reason:** Access to Kali ecosystem and security tooling.  
**Validation:** Live Build and package integration prototype.

## ADR-002 — Browser defaults
**Decision:** Brave primary browser, DuckDuckGo default search.  
**Status:** Product decision.  
**Validation:** Confirm distribution and privacy settings.

## ADR-003 — AI training boundary
**Decision:** Model training occurs outside KACS OS.  
**Status:** Product decision.  
**Consequence:** No Training Lab UI or training toolchain in the OS image; only verified student artifacts may be packaged.

## ADR-004 — Host workspace
**Decision:** Optional, user-approved `KACS/` directory on internal storage.  
**Status:** Planned.  
**Consequence:** Read-only host mounts by default; writes confined to the approved directory.

## ADR-005 — Existing assets
**Decision:** Preserve root-level `assest/` paths for now.  
**Status:** Current repository convention.  
**Consequence:** Do not silently rename to `assets/`.
