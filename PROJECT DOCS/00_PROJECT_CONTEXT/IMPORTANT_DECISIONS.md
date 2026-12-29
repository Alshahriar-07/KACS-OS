# Important Decisions

| ID | Decision | Status |
|---|---|---|
| ADR-001 | Kali Linux is the intended foundation. | Product decision |
| ADR-002 | Brave primary browser; DuckDuckGo default search. | Product decision |
| ADR-003 | Model training is external to the OS; no Training Lab UI. | Product decision |
| ADR-004 | Host workspace is opt-in and limited to `KACS/`. | Product decision |
| ADR-005 | Host volumes read-only by default. | Product decision |
| ADR-006 | Agent runtime must not have unrestricted root access. | Security requirement |
| ADR-007 | Agent actions are visible, auditable, and cancellable. | Security requirement |
| ADR-008 | Preserve current root `assest/` paths. | Current repository convention |
| ADR-009 | 20 GB OS + 8 GB persistence on 32 GB USB is not approved. | Open sizing issue |

## Change process
Do not silently reverse a decision. Add a dated entry to `DECISION_LOG.md` with context, alternatives, consequences, and affected documents.
