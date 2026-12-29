# Tool Protocol and Permissions

Each tool declares name, purpose, JSON schema, permission level, scope requirements, handler, timeout, output schema, audit fields, cancellation behavior, and error contract.

Levels:
- L0: read-only inspection.
- L1: operations inside approved KACS workspace.
- L2: controlled system configuration with explicit approval.
- L3: high-impact administration; disabled by default and requires deliberate confirmation.

The model cannot grant permissions. Out-of-scope network activity must be blocked by deterministic policy code.
