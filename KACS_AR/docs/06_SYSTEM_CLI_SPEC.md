# 06 — KACS System CLI Specification

## 1. Purpose and interaction model

The KACS System CLI is the primary human communication surface for KACS-AR. It combines natural-language chat, structured slash commands, live task events and system status. It is not merely a shell and must not confuse AI narration with actual command execution.

## 2. Layout

Suggested terminal layout:

```text
┌──────────────────────────────────────────────────────────────┐
│ KACS OS  | KACS Lite | RUNTIME ACTIVE | TASKS 1               │
├──────────────────────────────────────────────────────────────┤
│ Conversation / streamed response                              │
│                                                              │
│ KACS: I understand the goal. I am checking the current state. │
│                                                              │
│ TASK KACS-00042  RUNNING                                      │
│  ✓ Inspect system status                                      │
│  ✓ Read registered service state                              │
│  … Verify requested configuration                             │
├──────────────────────────────────────────────────────────────┤
│ kacs> _                                                       │
├──────────────────────────────────────────────────────────────┤
│ /help  /model  /history  /compact  /tasks  /status  /stop     │
└──────────────────────────────────────────────────────────────┘
```

Use compact typography, restrained color, clear status symbols, readable wrapping and keyboard-first navigation. Avoid giant cards, excessive borders and noisy animations. Provide accessible text-only mode.

## 3. Core commands

### Help and session
- `/help [command]` — show command list or detailed usage.
- `/new` — create a new conversation.
- `/clear` — clear visible terminal output only; does not delete history.
- `/exit` — close CLI client; does not automatically cancel persistent tasks.

### Model
- `/model` — show active model and runtime compatibility.
- `/model lite` — request switch to KACS Lite.
- `/model pro` — request switch to KACS Pro.
- `/model status` — show active model and pending switch.
Switching must respect active-task policy and preserve conversation state.

### History and context
- `/history` — list recent conversations.
- `/history list [--limit N]`
- `/history open <conversation-id>`
- `/history search <terms>`
- `/history export <conversation-id>`
- `/context` — show token budget, recent-turn count, summary version and retrieval references.
- `/compact [--preview]` — compact working context; never delete original transcript.

### Tasks
- `/tasks [--all]` — list tasks.
- `/task <task-id>` — inspect task and event timeline.
- `/pause <task-id>` — request safe pause.
- `/resume <task-id>` — resume after preflight/reconciliation.
- `/stop [task-id]` — cancel task or request safe stop.
- `/approve <approval-id>` — approve a pending operation after viewing impact.
- `/deny <approval-id>` — deny a pending operation.

### System and tools
- `/status` — OS, Runtime, model, storage and active task status.
- `/tools [search-term]` — list registered capabilities.
- `/tool <tool-id>` — show schema, permission and risk classification; does not execute it.
- `/events [task-id]` — inspect recent events.
- `/diagnostics` — Runtime health and diagnostic summary.

## 4. Natural-language input

Any input not recognized as a slash command is treated as a user goal or conversational message. The Runtime should detect whether the user is asking a question, requesting a task, or continuing an existing task. Ambiguous high-impact requests require clarification.

## 5. Output semantics

Use distinct event labels:
- `KACS:` model-generated explanation;
- `RUNTIME:` task/state information;
- `TOOL:` actual registered tool execution;
- `SYSTEM:` controller or OS result;
- `APPROVAL:` user decision required;
- `VERIFY:` evidence and verification result.

Never display a model claim as if a system operation actually happened.

## 6. Error handling

Errors should include:
- short human-readable summary;
- component and stable error code;
- task/step ID;
- whether any side effect may have occurred;
- safe next action;
- relevant diagnostic reference.

Avoid dumping secrets, tokens, private data or excessive raw logs into the CLI.
