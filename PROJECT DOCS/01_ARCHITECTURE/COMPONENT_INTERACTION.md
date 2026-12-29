# Component Interaction

Desktop UI communicates with local application services through versioned APIs. Agent runtime requests tools through a typed tool router. Privileged requests pass to a Rust system controller through authenticated local IPC and are independently authorized. Events flow back to the UI through a typed stream.

Exact endpoints, schemas, and IPC transport remain TBD until prototyped.
