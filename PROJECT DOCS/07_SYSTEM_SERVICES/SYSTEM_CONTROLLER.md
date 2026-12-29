# System Controller

Candidate Rust service mediates privileged OS operations. It exposes a small, versioned, typed API over authenticated local IPC. Validate peer identity, permissions, paths, arguments, limits, and operation state. Log requests and outcomes.

Never expose a generic unrestricted shell-as-root endpoint. Use OS authorization mechanisms and least privilege.
