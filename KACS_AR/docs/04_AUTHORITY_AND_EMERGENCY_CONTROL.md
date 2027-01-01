# 04 — AI Authority, Security Boundaries & Emergency Stop

## 1. Authority model

KACS should feel system-native and be able to manage authorized OS functions. However, AI authority and execution authority are different:

- **AI authority:** understand goals, inspect allowed state, plan and request capabilities.
- **Runtime authority:** manage task lifecycle, validate model output, enforce budgets and route requests.
- **Controller authority:** authorize and execute OS operations using OS-enforced permissions.
- **Kernel authority:** enforce process, filesystem, device and resource boundaries.

The model is not given an unrestricted root shell or persistent root credentials. A model-generated request is never itself authorization.

## 2. Capability tiers

A practical default classification:

- **Tier 0 — Read-only:** system information, service status, logs permitted to the user, configuration inspection.
- **Tier 1 — Low-impact reversible:** user-scoped preference changes, safe cache cleanup, reversible noncritical settings.
- **Tier 2 — Administrative / disruptive:** service changes, package changes, network configuration changes, account or permission changes. Require explicit approval and clear impact summary.
- **Tier 3 — Destructive / security-critical:** disk/partition changes, bulk deletion, boot/security policy changes, credential or access-control changes. Require strong confirmation, preflight checks and recovery plan; some operations may be disallowed by product policy.

Risk tier is attached to the registered tool, not guessed solely from the model's description.

## 3. Controller enforcement

For every operation:
1. authenticate caller/session;
2. validate tool ID, version and arguments;
3. check user permissions and policy;
4. check scope, preconditions and resource limits;
5. verify approval if required;
6. dispatch through a narrow native service interface;
7. capture result and audit event;
8. return structured outcome and verification data.

Do not expose a general-purpose privileged command executor as the default tool. If a terminal capability exists for legitimate administration, it must be constrained, visible, auditable and subject to the same policy boundary.

## 4. Ctrl + Double ESC emergency control

### Proposed gesture
`Ctrl + ESC`, followed by a second `ESC` within a short configurable window (suggested initial window: 1.0 second). The exact key sequence must be tested against the desktop environment and terminal key handling. Provide a configurable alternative if the window manager intercepts it.

### Expected behavior
- Emergency Controller receives the gesture independently of the model.
- Immediately reject new task dispatches.
- Signal cancellable in-flight operations to stop.
- Stop model generation and agent-loop progression.
- Cancel pending queued operations.
- Preserve transcript, task state, audit trail and last known step.
- Mark tasks as `interrupted` or `paused_for_emergency`, not falsely `completed`.
- Show a persistent CLI emergency banner and require explicit user action to resume.
- On resume, reconcile in-flight operations before any retry.

### Important limitation
Some kernel operations or external actions may not be instantly cancellable. The UI must report which operations were stopped, which are still settling, and which require inspection. The emergency controller must not corrupt filesystems by force-killing critical system operations blindly.

### Independent implementation
Implement the shortcut handler in a trusted OS-level input/service layer, not as an LLM tool or a chat command. Also provide a hardware/desktop-independent emergency API for tests and accessibility alternatives.
