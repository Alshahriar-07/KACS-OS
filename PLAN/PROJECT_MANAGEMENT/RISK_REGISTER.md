# Risk Register

| Risk | Impact | Mitigation |
|---|---|---|
| Installer damages existing OS/data | Critical | Manual preview, explicit confirmation, disposable-disk tests |
| Agent privilege escalation | Critical | Unprivileged agent, narrow Rust controller API |
| Host filesystem corruption | High | Read-only default, filesystem-state checks, path confinement |
| Model license/provenance issue | High | Verify exact revision and redistribution rights |
| Model incompatible with runtime | High | Architecture/tokenizer/runtime validation |
| ISO exceeds USB capacity | High | Measure artifacts, optional packs, larger USB |
| Wi-Fi/GPU unsupported | Medium/High | Hardware matrix, fallback behavior |
| Tool package names drift | Medium | Validate against pinned repository snapshot |
| Prompt injection | High | Treat external content as untrusted, deterministic policy checks |
| Overloaded UI | Medium | Task-based information architecture and usability testing |
