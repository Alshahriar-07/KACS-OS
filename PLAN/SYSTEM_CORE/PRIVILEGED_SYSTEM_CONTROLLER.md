# Privileged System Controller

A Rust service is the candidate privileged boundary between the unprivileged agent runtime and OS administration.

## Requirements
- Expose a small, versioned, typed API.
- Authenticate local IPC peers.
- Enforce permissions independently of model output.
- Validate paths, arguments, resource limits, and operation state.
- Log actor, request, decision, and result.
- Support cancellation and bounded execution.
- Deny unknown operations by default.

Do not provide a generic unrestricted shell-as-root endpoint.
