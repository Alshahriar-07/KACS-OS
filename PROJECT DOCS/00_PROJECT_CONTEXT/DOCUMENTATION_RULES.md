# Documentation Rules

> Authority (ADR-019): root context files are canonical; `PROJECT DOCS/` holds detailed specifications; `PLAN/` is a frozen archive. Duplicated context files under `PROJECT DOCS/00_PROJECT_CONTEXT/` are compatibility pointers only.

- Use relative Markdown links and verify them before completion.
- State whether a claim is confirmed, proposed, or unresolved.
- Never label planned work as implemented.
- Keep one canonical specification per subsystem; link to it rather than duplicating it.
- Use stable requirement IDs (`KOS-###`) and decision IDs (`ADR-###`).
- Include date, owner, status, and evidence for important changes.
- Record assumptions and validation steps.
- Keep security requirements explicit and testable.
- Avoid generic filler. If unknown, write `TBD — requires validation`.
