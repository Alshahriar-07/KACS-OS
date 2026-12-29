# Decision Log

## ADR-001 — Kali foundation
**Decision:** Kali Linux is the intended base.  
**Reason:** Kali ecosystem and security tooling.  
**Validation:** Live Build prototype required.

## ADR-002 — Browser defaults
**Decision:** Brave primary; DuckDuckGo default search.  
**Validation:** Verify packaging and default configuration.

## ADR-003 — External model training
**Decision:** Train/distill student models outside the OS; package only verified artifacts.  
**Consequence:** No Training Lab or training toolchain in the OS image.

## ADR-004 — Host workspace
**Decision:** Opt-in `KACS/` directory; read-only host volumes by default.  
**Validation:** Filesystem-state and path-confinement tests.

## ADR-005 — Existing assets
**Decision:** Preserve current `assest/` paths.  
**Consequence:** No automatic rename or move.
