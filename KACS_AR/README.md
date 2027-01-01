# KACS Autonomous Runtime (KACS-AR)
## Full System Architecture & Implementation Plan

**Document status:** Architecture proposal  
**Product:** KACS OS  
**Component:** KACS Autonomous Runtime  
**Core principle:** Build the Runtime alongside the OS; begin model-training-data engineering and training only after the main OS implementation is substantially complete and its real interfaces can be inspected.

KACS-AR is a native core system component of KACS OS. It is not a standalone chatbot or a GUI automation tool. It receives user goals through the KACS System CLI, reasons using the currently selected KACS model, plans work, discovers available native capabilities, requests execution through the KACS System Controller, verifies results, and maintains persistent conversation and task state.

The AI may plan and request operations. The OS-owned controller remains the authority that validates and performs them. “System-level” means deeply integrated with OS services and capable of authorized administrative operations; it does **not** mean unrestricted, unreviewed execution or removal of security boundaries.

## Package contents

- `docs/01_PRODUCT_REQUIREMENTS.md` — goals, non-goals and requirements.
- `docs/02_ARCHITECTURE.md` — components, boundaries and data flow.
- `docs/03_AUTONOMOUS_LOOP.md` — goal-to-completion task lifecycle.
- `docs/04_AUTHORITY_AND_EMERGENCY_CONTROL.md` — authority model and Ctrl + Double ESC.
- `docs/05_CONTEXT_AND_PERSISTENT_HISTORY.md` — long-chat context and durable history.
- `docs/06_SYSTEM_CLI_SPEC.md` — CLI UX and command specification.
- `docs/07_DATA_AND_STORAGE.md` — persistence model.
- `docs/08_BUILD_ROADMAP.md` — build Runtime alongside OS; training later.
- `docs/09_TESTING_AND_ACCEPTANCE.md` — validation and release gates.
- `docs/10_DECISIONS_AND_OPEN_QUESTIONS.md` — architecture decisions and unresolved choices.

## Non-negotiable design rules

1. KACS-AR is built in parallel with the OS, not bolted on after OS completion.
2. The model is replaceable. Lite and Pro use the same Runtime contracts; only one model is active at a time.
3. The Runtime must not invent capabilities. Tool availability and schemas come from the actual OS Tool Registry.
4. The model never directly receives unrestricted root credentials.
5. The System Controller enforces permissions, policy, scope, validation, resource limits and audit logging.
6. Chat history, compacted summaries and task state are persistent and separate.
7. Compaction must never delete the canonical conversation transcript.
8. A task does not become successful merely because the model says it is finished; the result must be verified.
9. Emergency stop blocks new work and cancels cancellable work, while recording what could not be interrupted safely.
10. Model training and final OS-specific knowledge-base generation start after the main OS implementation is complete enough to inspect accurately. Runtime interfaces and test fixtures are developed from the beginning.
