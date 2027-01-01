# 01 — Product Requirements

## 1. Product definition

KACS Autonomous Runtime (KACS-AR) is the native autonomous intelligence runtime of KACS OS. It provides a persistent, goal-driven interface between the user, the active AI model and the operating system's native services.

It is a system component, not merely a chat application. The main user-facing communication surface is the KACS System CLI.

## 2. Primary user outcome

The user describes an outcome in natural language. KACS should:
- understand and clarify ambiguous goals;
- inspect relevant system state using registered read-only capabilities;
- form a plan with explicit prerequisites and expected results;
- select tools from the real registry;
- request operations through the System Controller;
- stream meaningful progress to the CLI;
- inspect and verify outcomes;
- diagnose failures and replan within bounded limits;
- stop and explain when blocked, unsafe, unauthorized or unable to verify completion;
- preserve conversation and task state across sessions and OS restarts.

## 3. Core requirements

### Runtime
- Native service/component managed by KACS OS.
- Starts and stops through OS service lifecycle.
- Model-provider adapter boundary; one active model at a time.
- Persistent task lifecycle: queued, planning, awaiting approval, running, verifying, paused, completed, failed, cancelled, interrupted.
- Structured events with stable IDs and timestamps.
- Checkpointing and restart recovery.
- Bounded retries, execution time, token/cost budget and resource usage.
- Idempotency keys for operations where duplicate execution could cause harm.
- Task cancellation and pause/resume where supported.

### AI and model
- Model proposes plans and structured tool requests.
- Runtime validates model output against schemas.
- Model cannot grant itself permissions or change controller policy.
- Lite and Pro share the same tool contracts and Runtime behavior.
- Model switching must not silently corrupt an active task. Define a safe policy: defer switch until a task reaches a checkpoint or explicitly pause it.

### Context and history
- Canonical transcript persists independently of model context windows.
- Summaries are derived artifacts, not replacements for original messages.
- Retrieval brings relevant earlier facts, decisions and task references into context.
- User can list, open, search, export and delete conversations according to OS data policy.
- `/compact` compacts working context without deleting the transcript.

### CLI
- Interactive streaming interface.
- Slash commands, command completion, help and clear error messages.
- Natural-language requests and slash commands coexist.
- Distinguish model commentary from actual Runtime events and controller results.
- Show task ID, status, current step, approvals and errors.

### Security and control
- System Controller is the sole authority for OS-changing operations.
- Least-privilege service identities and capability-based authorization.
- High-impact changes require explicit approval unless a narrowly defined policy allows them.
- All operations are auditable.
- Emergency stop is available independently of the model.

## 4. Non-goals

- GUI mouse/keyboard/screen automation as the primary control mechanism.
- Giving model-generated code unrestricted root access.
- Treating every user request as permission to modify the system.
- Infinite autonomous loops or unlimited retries.
- Claiming success without observable verification.
- Training the final model against guessed or undocumented OS behavior.

## 5. Product success criteria

A user can submit a supported goal, watch the Runtime execute observable steps, interrupt it, resume it, inspect its history, and receive a truthful verified result or a precise blocked/failed report. The same Runtime contracts work with Lite and Pro.
