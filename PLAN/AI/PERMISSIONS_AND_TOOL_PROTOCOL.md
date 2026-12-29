# Permissions and Tool Protocol

Every tool definition must include: stable name, purpose, JSON schema, permission level, scope requirements, handler, timeout, output schema, audit fields, cancellation behavior, and error contract.

## Permission levels
- L0 — read-only inspection.
- L1 — operations inside an approved KACS workspace.
- L2 — controlled system configuration with explicit user approval.
- L3 — high-impact administrative operations; disabled by default and require deliberate confirmation.

The agent process must not run as unrestricted root. Use a separate privileged Rust controller exposing narrow typed APIs over an authenticated local IPC channel. Apply OS-level authorization (for example Polkit/D-Bus/systemd where appropriate), capabilities, namespaces, cgroups, and filesystem ACLs.

Network testing requires explicit target authorization and scope enforcement. Out-of-scope targets must be blocked by deterministic policy code, not merely discouraged in a prompt.
