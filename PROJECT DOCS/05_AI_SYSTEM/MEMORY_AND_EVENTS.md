# Memory and Events

Separate ephemeral task state from durable project context. Persist only useful approved context. Store credentials in a protected vault, not plaintext database fields or logs.

Typed events should cover task creation, plan update, tool start/result, approval request/decision, finding/evidence creation, pause, cancellation, completion, and errors. Include event ID, task ID, timestamp, actor, permission level, scope reference, and sanitized payload.
