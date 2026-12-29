# Risk Register

| Risk | Impact | Mitigation |
|---|---|---|
| Installer damages existing OS/data | Critical | Manual preview, explicit confirmation, disposable-disk tests |
| Agent privilege escalation | Critical | Unprivileged runtime, narrow controller API |
| Host filesystem corruption | High | Read-only default, state checks, path confinement |
| Model license/provenance issue | High | Verify exact revision and redistribution rights |
| Model/runtime incompatibility | High | Architecture/tokenizer/runtime validation |
| ISO exceeds USB capacity | High | Measure artifacts, optional packs, larger USB |
| Wi-Fi/GPU unsupported | Medium/High | Hardware matrix and fallback |
| Package names drift | Medium | Validate pinned repository metadata |
| Prompt injection | High | Treat external content as untrusted; deterministic policy |
| UI becomes cluttered | Medium | Information architecture and usability tests |
| Local AI model binaries accidentally committed | High | `.gitignore` excludes `AI MODELS/`, `ai models/`, `*.gguf`, `*.crdownload`; never stage untracked model files; inspect `git status` before commit |
| Asset provenance/license or inventory mismatch (10 actual files vs 11 expected) | Medium | Preserve originals byte-for-byte; hashes in asset manifest; resolve OQ-018 and OQ-022 without inventing files |
