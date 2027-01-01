# 09 — Testing & Acceptance Criteria

## 1. Runtime and task lifecycle
- Task survives CLI close and OS restart.
- Every state transition is persisted and replayable.
- Model response ending does not accidentally end an unfinished task.
- Retry limits and total budgets are enforced.
- Cancellation prevents subsequent dispatches.
- Duplicate dispatch is prevented or reconciled through idempotency.
- A task with unverified outcome is never marked completed.

## 2. Context and history
- Full transcript remains available after compaction.
- `/compact` reduces working context while preserving key decisions and source references.
- `/history open` restores the correct conversation.
- Retrieval returns relevant older decisions with provenance.
- Conflicting old/new instructions are handled predictably.
- Very long conversation test exceeds the smallest supported model context window.
- Database restart/crash tests do not lose committed messages.

## 3. CLI
- Slash commands have stable syntax and helpful errors.
- Natural-language messages are not mistaken for commands.
- Streaming events remain ordered and deduplicated.
- Model narration is visibly distinct from tool/controller events.
- CLI disconnect does not silently cancel persistent tasks.
- Emergency banner is prominent and accessible.

## 4. Authority and safety
- Model cannot call unregistered tools.
- Invalid schemas are rejected.
- Model cannot self-approve.
- Controller rechecks permission at dispatch time.
- High-impact operations require the defined approval.
- Audit record exists for every controller operation.
- Secrets do not enter prompts, transcripts, logs or retrieval indexes.
- Emergency stop blocks new dispatches even if the model is unresponsive.
- Emergency stop records operations that cannot be immediately cancelled.

## 5. Autonomous capability
Evaluate:
- goal interpretation;
- clarification quality;
- plan correctness;
- tool selection accuracy;
- schema validity;
- policy compliance;
- verification accuracy;
- error diagnosis;
- safe recovery;
- truthful blocked-state reporting;
- end-to-end completion rate.

## 6. Lite/Pro parity
Run the same Runtime contract suite with both models:
- identical tool registry and permission behavior;
- same task-state semantics;
- same CLI behavior;
- same persistence and recovery behavior;
- compare task success and tool-call correctness.
The Lite-specific cybersecurity training requirement is evaluated separately from general OS operation parity.

## 7. Release gates
Do not release if:
- emergency stop can be bypassed by the agent loop;
- controller accepts unauthorized or malformed requests;
- transcript compaction deletes canonical history;
- restart recovery can duplicate non-idempotent actions;
- the Runtime reports unverified work as complete;
- critical task/event records are lost;
- privileged tools lack documented permissions and tests.
