# 02 — System Architecture

## 1. High-level architecture

```text
                 USER
                   |
                   v
          KACS SYSTEM CLI
       (chat + slash commands)
                   |
                   v
        KACS AUTONOMOUS RUNTIME
      +------------+-------------+
      |            |             |
      v            v             v
  AI ADAPTER   CONTEXT ENGINE  TASK MANAGER
      |            |             |
      v            v             v
 ACTIVE MODEL   HISTORY/RAG    TASK STORE
 (Lite OR Pro)      |          EVENT LOG
      |             |             |
      +-------------+-------------+
                    |
                    v
             AGENT LOOP
      Understand -> Plan -> Act
       -> Observe -> Verify
       -> Diagnose/Replan
                    |
                    v
              TOOL REGISTRY
        (real capabilities + schemas)
                    |
                    v
          POLICY / AUTHORIZATION
                    |
                    v
          KACS SYSTEM CONTROLLER
                    |
                    v
       KACS OS SERVICES / SUBSYSTEMS
                    |
                    v
             LINUX KERNEL
```

Cross-cutting services: event bus, audit log, emergency controller, telemetry, configuration and persistent storage.

## 2. Component responsibilities

### KACS System CLI
Accepts user input and renders chat, task events, approvals, command output and history. It is a client of the Runtime API, not the place where privileged operations execute.

### KACS Autonomous Runtime
Owns the agent loop, model calls, task state transitions, budgets, checkpoints, cancellation, recovery and result reporting. It remains operationally independent from any one model.

### AI Adapter
Provides a consistent interface to KACS Lite or KACS Pro. Handles provider/model configuration, streaming, structured output, timeout and error normalization. Exactly one model is active for a session/task policy.

### Context Engine
Builds a bounded model context from the current message, recent turns, durable summary, relevant retrieved history, task state and registered tool descriptions. It does not own the canonical transcript.

### Task Manager
Creates and persists task records, steps, checkpoints, state transitions, retry counters, deadlines and recovery metadata.

### Tool Registry
Publishes only implemented OS capabilities. Each tool has a stable ID, version, input/output schema, description, risk classification, permission requirements, timeout and verification method.

### Policy / Authorization
Evaluates whether a requested operation is allowed in the current user/session/system context. The model cannot bypass this layer.

### KACS System Controller
The privileged execution boundary. It validates requests again, dispatches to native OS services, applies resource and permission limits, records results and returns structured outcomes. It should expose narrow operations rather than a general unrestricted root shell.

### Event Engine
Streams typed events to CLI and stores them durably. Examples: task.created, plan.updated, tool.started, approval.required, tool.completed, verification.failed, task.paused.

### Emergency Controller
Independent of model inference. Receives the emergency shortcut and other OS-level stop signals, blocks new dispatches, requests cancellation and marks the task state accurately.

## 3. Trust boundaries

1. **Untrusted input:** user text, retrieved documents, tool output and model output.
2. **Reasoning boundary:** model proposes; Runtime validates structure and task policy.
3. **Authorization boundary:** policy service evaluates permissions and approvals.
4. **Privileged boundary:** System Controller performs approved operations.
5. **Kernel boundary:** Linux enforces OS-level permissions and resource isolation.

Never pass reusable root credentials into model context. Never interpret arbitrary model text as a shell command. Tools must be explicit, typed and allowlisted.

## 4. Runtime API concepts

Internal API families:
- `conversation.*` — create, append, list, retrieve, compact, export.
- `task.*` — create, inspect, pause, resume, cancel, recover.
- `plan.*` — persist plan and step status.
- `tools.*` — list, describe, validate and dispatch registered tools.
- `approval.*` — request, approve, deny and expire approvals.
- `events.*` — subscribe, replay and acknowledge event streams.
- `system.*` — read system status and request controller operations.
- `emergency.*` — stop, status and controlled reset.

Use versioned schemas. The CLI and Runtime should communicate over a local authenticated IPC/API channel, not by scraping terminal output.
