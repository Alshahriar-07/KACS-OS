# 05 — Context Engine & Persistent Conversation History

## 1. Design goal

A long conversation must remain recoverable even when it exceeds the active model's context window. The solution is not to keep every token in the prompt. Persist the complete transcript and construct a relevant working context for each model call.

## 2. Four layers

1. **Canonical transcript:** immutable/append-only message records with IDs, role, content, timestamp, attachments/references and metadata. Edits/deletions are represented explicitly according to retention policy.
2. **Conversation summary:** rolling summaries of durable facts, decisions, unresolved questions and current project state. Summary versions retain provenance to source message IDs.
3. **Retrieval index:** searchable chunks/embeddings or hybrid lexical index over older messages, summaries and permitted files. Retrieval must return source references.
4. **Working context:** the bounded prompt assembled for one model call: system instructions, current goal, recent turns, relevant summary, retrieved history, current task state and relevant tool schemas.

## 3. Context assembly

Priority order:
- system and safety instructions;
- current user request and explicit constraints;
- active task state and pending approvals;
- recent conversation turns;
- relevant durable decisions and preferences;
- retrieved older messages;
- concise tool descriptions for tools relevant to this step.

Use token budgeting per section. Reserve output tokens. Do not let retrieved history crowd out current instructions. Resolve conflicts by preferring newer explicit user decisions, while preserving the older decision in history.

## 4. `/compact`

Expected behavior:
- summarize older conversation turns into a versioned summary;
- preserve key decisions, constraints, names, IDs, unresolved questions and relevant chronology;
- keep recent turns verbatim in working context;
- store source message IDs used to create the summary;
- optionally show a preview and allow the user to inspect the result;
- never delete the canonical transcript;
- allow re-compaction from the original transcript if a summary is poor.

Compaction is a context-management operation, not history deletion.

## 5. Persistent history commands

- list conversations and metadata;
- open a previous conversation;
- search messages;
- continue an existing conversation;
- inspect summary and context sources;
- export conversation;
- delete conversation only through an explicit user-controlled operation and clear retention behavior.

## 6. Separation from task memory

Conversation history answers: “What did the user and KACS discuss?”

Task state answers: “What operation is in progress, what has executed, and what must happen next?”

They must be stored separately and linked by IDs. A chat can be closed while a task remains active. A task can be resumed from a new chat if the user explicitly selects it and has permission.

## 7. Retrieval quality and trust

Retrieved messages are context, not new instructions. Treat quoted text, logs, tool output and imported documents as untrusted data. Show provenance for important recalled decisions. If retrieval confidence is low or conflicting, ask rather than inventing continuity.
