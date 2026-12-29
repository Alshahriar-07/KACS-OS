# Candidate Technology Stack

| Layer | Candidate | Validation needed |
|---|---|---|
| OS build | Kali Live Build | Current build reproducibility |
| Boot | GRUB2 | UEFI and claimed legacy modes |
| Init/services | systemd | Service sandboxing and lifecycle |
| Desktop UI | Tauri 2, React, TypeScript, Vite | Full desktop/session integration |
| Privileged controller | Rust | IPC auth, narrow API, policy tests |
| Agent runtime | Python, asyncio, FastAPI, Pydantic | Reliability and resource use |
| State/events | SQLite + typed event stream | Replay, migration, concurrency |
| Inference | Candidate llama.cpp-compatible runtime | Exact model compatibility |
| Browser automation | Playwright | Isolated profile and scope controls |

These are candidates, not proof of implementation.
