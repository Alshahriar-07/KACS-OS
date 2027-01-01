# 10 — Decisions & Open Questions

## Decisions established by the current product direction

1. KACS-AR is a core KACS OS system component.
2. Runtime development begins alongside OS development.
3. Main model-training data preparation/training starts after the main OS implementation is complete enough to inspect accurately.
4. KACS Lite and KACS Pro are separate model identities; one active model at a time.
5. Both models use the same Runtime, tool registry, controller and OS interfaces.
6. Lite receives additional cybersecurity knowledge training; Pro does not need that additional training stage under the current requirement.
7. KACS System CLI is the primary communication interface.
8. Chat history and task state must be persistent.
9. `/compact` must preserve the original transcript.
10. Ctrl + Double ESC is the proposed emergency-stop gesture.
11. KACS is goal-driven and must inspect/verify outcomes, recover safely and explain blockers.
12. No GUI screen-control automation as the primary system interface.

## Decisions to confirm during implementation

- Exact OS service manager and Runtime process ownership.
- IPC choice: Unix domain sockets, D-Bus, gRPC over local socket, or a combination.
- Exact database and migration framework.
- Search strategy for history: full-text first, hybrid/vector only if justified.
- Exact emergency key sequence timing and desktop-environment integration.
- Which operations require approval, and which are prohibited.
- Whether a task may continue after the originating user session logs out.
- Model-switch behavior when a task is running.
- Conversation retention, export, backup and deletion policy.
- Supported model context budgets and compaction thresholds.

## Open implementation questions

These should be resolved from the actual KACS OS architecture, not guessed:
- What native subsystems and service APIs will exist?
- Which operations can be safely exposed as typed tools?
- Which tools need privileged helper services?
- What is the OS's identity/session model?
- How will the CLI authenticate to the Runtime?
- Which events must survive a power loss?
- How will the Runtime verify each class of operation?
- What is the supported offline behavior if no model is available?

## Final design principle

KACS-AR should be powerful because it has deep, well-designed integration with the OS—not because it bypasses the OS's own controls. The Runtime plans and coordinates; the System Controller authorizes and executes; the kernel enforces the final boundary.
