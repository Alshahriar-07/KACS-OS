# AI Architecture

Components: agent runtime, planner, tool router, permission/scope policy, execution manager, observation collector, verifier, memory/context manager, model manager, and reporting.

The model proposes plans and structured tool calls. Deterministic code validates schemas, permissions, scope, resource limits, and operation results. Model text must never directly authorize privileged actions.
