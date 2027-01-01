# 03 — Autonomous Task Lifecycle

## 1. Main loop

```text
Receive Goal
    |
    v
Normalize + Understand
    |
    +--> Ambiguous? --> Ask one focused clarification
    |
    v
Inspect relevant state (read-only first)
    |
    v
Create Plan + Success Criteria
    |
    v
Check policy, permissions, risk and budgets
    |
    +--> Approval needed? --> Wait for user decision
    |
    v
Select registered tool
    |
    v
Validate structured arguments
    |
    v
System Controller dispatch
    |
    v
Observe structured result + events
    |
    v
Verify expected state
    |
    +--> Verified? --> Next step / Complete
    |
    +--> Recoverable failure? --> Diagnose + bounded replan
    |
    +--> Blocked / unsafe / budget exhausted?
                    |
                    v
             Stop + explain
```

## 2. Task states

- `queued`: accepted but not started.
- `understanding`: interpreting the goal and constraints.
- `planning`: creating or updating a plan.
- `awaiting_approval`: a required approval is pending.
- `running`: a step is being dispatched or observed.
- `verifying`: checking whether the intended result occurred.
- `paused`: user or policy paused the task.
- `completed`: success criteria verified.
- `failed`: execution failed and no permitted recovery remains.
- `blocked`: needs missing permission, information or external condition.
- `cancelled`: cancellation completed.
- `interrupted`: emergency stop or system shutdown interrupted execution; recovery assessment required.

State transitions must be explicit and persisted before/after important operations.

## 3. Plan representation

Each plan step should include:
- stable step ID and order;
- objective and rationale;
- tool ID and version;
- typed input arguments;
- prerequisites;
- expected observable result;
- risk classification;
- approval requirement;
- timeout and retry policy;
- idempotency key where applicable;
- verification procedure;
- status and timestamps.

## 4. Replanning rules

Replanning is allowed when:
- a tool returns a recoverable error;
- observed system state differs from the plan assumption;
- verification fails;
- a prerequisite changes.

Before retrying, Runtime checks whether the previous operation may already have succeeded. Avoid duplicate side effects. Do not retry indefinitely. Set global and per-step limits for attempts, elapsed time, resource use and model calls.

## 5. Completion rules

A task is complete only when:
1. all required steps are complete;
2. success criteria have observable evidence;
3. no required approval remains unresolved;
4. the final report distinguishes verified facts from assumptions.

If verification is impossible, report `blocked` or `unverified`, not success.

## 6. Long-running tasks

Persist task state outside model context. The model can be called repeatedly, but the Task Manager owns the lifecycle. Support checkpoints, pause/resume, restart recovery, deadlines and user cancellation. On restart, inspect the last checkpoint and reconcile any operation that may have been in-flight before deciding whether it is safe to continue.
