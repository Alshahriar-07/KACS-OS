# Agent Memory and Events

Persist only useful, user-approved project context. Separate short-lived task state from durable project records. Store secrets in a protected credential store, not plain SQLite fields or logs.

Events should be typed and replayable where feasible: task created, plan updated, tool started, output received, approval requested, approval resolved, finding created, evidence saved, task paused/cancelled/completed, and error raised.

Every event should include task ID, event ID, timestamp, actor, permission level, scope reference, and sanitized payload.
