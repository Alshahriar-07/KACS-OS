# AI Agent Architecture

## Candidate components
- Python 3 agent runtime using asyncio, FastAPI, Pydantic.
- Model inference service, potentially llama.cpp after compatibility tests.
- Planner, tool router, execution manager, observation collector, verifier, memory/context manager, report generator.
- SQLite for local state; typed event stream (SSE or WebSocket) for live activity.
- Rust system controller for narrowly scoped privileged operations.

## Agent cycle
1. Parse user goal.
2. Produce a structured plan.
3. Check authorization, scope, and permission level.
4. Select an approved tool.
5. Execute within limits.
6. Collect structured output.
7. Verify result.
8. Replan or stop safely.
9. Present findings and action log.

## Fast path
Simple, deterministic, low-risk operations should use direct handlers rather than unnecessary model round trips. Complex tasks may use planning. Parallelize only independent, bounded tasks.

## Reliability
Validate tool arguments, set timeouts, cap output, handle cancellation, retry only safe idempotent actions, and distinguish model claims from verified results.
