# 08 — Build Roadmap: Runtime Alongside OS, Training Later

## Guiding timeline

**KACS Autonomous Runtime is built together with KACS OS. Model training and final OS-specific knowledge engineering begin after the main OS implementation is complete enough to inspect.** These are different workstreams and must not be confused.

## Stage 0 — Architecture contracts (early OS development)
- Approve component boundaries and trust model.
- Define Runtime API, event schema, task state machine and tool schema format.
- Define CLI interaction contract.
- Define emergency controller interface.
- Create fake/mock OS tools for early development.
- Establish versioning and migration strategy.

Deliverable: architecture contracts and executable interface tests.

## Stage 1 — Runtime skeleton (alongside core OS)
- Implement Runtime service lifecycle.
- Implement AI adapter interface with a mock model.
- Implement task manager and persistent state.
- Implement event engine and CLI client.
- Implement slash-command parser.
- Implement model selection abstraction (one active model).
- Implement pause/cancel and emergency-stop API.

Deliverable: user can chat with a mock model, create a task, see events and recover state after restart.

## Stage 2 — Native OS integration (as OS services appear)
- Integrate System Controller.
- Add Tool Registry and typed schemas.
- Add read-only system inspection tools first.
- Add approval workflow and audit log.
- Add selected low-impact reversible operations.
- Add result verification contracts.
- Integrate Ctrl + Double ESC at OS input/service layer.
- Add resource budgets and policy enforcement.

Deliverable: Runtime operates actual implemented OS services through controlled native interfaces.

## Stage 3 — Autonomous loop and resilience
- Implement understand/plan/act/observe/verify/replan loop.
- Add bounded retries and idempotency.
- Add checkpoint/restart reconciliation.
- Add long-running task pause/resume.
- Add diagnostics and failure reports.
- Add event replay and CLI timeline.

Deliverable: supported goals can be completed end-to-end with truthful verification.

## Stage 4 — Context and history
- Implement canonical transcript persistence.
- Implement summary generation and provenance.
- Implement full-text search and context assembly.
- Implement `/history`, `/context` and `/compact`.
- Test very long conversations and restart recovery.

Deliverable: long conversations remain retrievable without forcing the full transcript into every model prompt.

## Stage 5 — Main OS implementation completion
- Freeze and document actual OS interfaces.
- Inventory all implemented tools, services, schemas, permissions and error codes.
- Mark every feature as implemented, partial, experimental or planned.
- Stabilize Runtime/Controller contracts.
- Collect representative, privacy-reviewed operational traces.

Deliverable: an accurate implementation baseline for training and knowledge engineering.

## Stage 6 — Knowledge engineering and model training (after main OS work)
A separate Knowledge Engineering process inspects the real repository and running OS:
- generate documentation for actual components and tools;
- capture schemas, preconditions, permissions, workflows and error handling;
- build retrieval corpus with version and source provenance;
- exclude secrets and private user data;
- distinguish implemented behavior from plans.

Training work:
- KACS Lite: KACS identity/behavior, OS workflows and tool-use competence, plus the additional cybersecurity knowledge training required for Lite.
- KACS Pro: KACS identity/behavior, OS workflows and tool-use competence; no additional cybersecurity knowledge training stage is required under the current product requirement.
- Both use the same Runtime/tool contracts and must meet capability-parity tests for supported OS operations.
- Only one model active at a time.

Deliverable: model artifacts, RAG corpus, evaluation report and compatibility manifest.

## Stage 7 — Evaluation and release hardening
- Run full acceptance suite on Lite and Pro.
- Validate permissions, emergency stop, persistence, context retrieval and restart recovery.
- Test upgrades and database migrations.
- Security review of every privileged tool.
- Release only when the controller and Runtime fail safely.

## Workstream separation

| Workstream | Starts | Main output |
|---|---|---|
| KACS OS | Project start | OS services and subsystems |
| KACS-AR | Alongside OS | Autonomous Runtime and CLI |
| System Controller / Tool Registry | Alongside OS | Native controlled execution |
| Context & history | Alongside Runtime | Durable conversations |
| Final OS knowledge engineering | After main OS implementation | Accurate RAG corpus |
| Lite/Pro training | After main OS implementation and data readiness | Model artifacts |
| Evaluation | From Runtime prototype onward; final gate after training | Verified capability report |
