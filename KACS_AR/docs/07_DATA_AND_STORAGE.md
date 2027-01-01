# 07 — Persistent Data & Storage Design

## 1. Storage principles

- Local-first and OS-managed.
- Separate conversation data, task state, tool audit data and model configuration.
- Transactional writes for state transitions.
- Schema migrations and versioned records.
- Secrets stored in the OS credential facility, never in chat transcripts or model prompts.
- Retention and export behavior documented and user-controllable.

## 2. Logical entities

### Conversation
`conversation_id`, title, created_at, updated_at, active_summary_id, status, metadata.

### Message
`message_id`, conversation_id, sequence, role, content, created_at, attachments, provenance, visibility metadata.

### Summary
`summary_id`, conversation_id, version, summary_text, source_message_range/IDs, created_at, model/version, validation status.

### Task
`task_id`, conversation_id (nullable), goal, state, active_model_id, created_at, updated_at, deadline, budget, checkpoint_id, outcome.

### TaskStep
`step_id`, task_id, order, tool_id, tool_version, arguments reference, state, timestamps, attempt count, idempotency key, verification result.

### Event
`event_id`, task_id, sequence, event_type, payload, timestamp, correlation_id.

### Approval
`approval_id`, task_id, step_id, requested_by, impact_summary, status, expires_at, decided_at.

### AuditRecord
`audit_id`, actor, action, target, policy decision, approval reference, result, timestamp, correlation_id.

### ToolDefinition
`tool_id`, version, schema, risk tier, permission requirements, timeout, verification contract, enabled state.

## 3. Technology direction

Start with a robust local transactional database (SQLite is a reasonable first implementation) for conversations, task metadata, event records and approvals. Use migrations from the beginning. Add a search index for full-text history. Add vector retrieval only when evaluation shows it improves recall; do not introduce a vector database merely for fashion.

Large attachments and logs may be stored as files with database references, checksums and access controls. Do not store secrets in the vector index.

## 4. Crash consistency

Persist:
- task state before dispatch;
- operation intent and idempotency key;
- controller result;
- verification outcome;
- state transition and event.

On restart, identify operations left in-flight. Query controller/service state to reconcile them. Never blindly replay a potentially non-idempotent operation.

## 5. Backup and deletion

Provide an OS-managed backup/export mechanism. Deletion must cover transcript, summaries and retrieval indexes according to the user's chosen retention policy. Audit records may have separate system retention requirements; explain this clearly.
