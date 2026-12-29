# PROJECT_BRAIN

## Product identity
KACS OS = Kali Agentic Cyber Security OS. A portable, AI-native cybersecurity research OS, based on Kali Linux.

## Non-negotiable product principles
1. It must behave and feel like an operating system/workstation, not a web dashboard pretending to be an OS.
2. Preserve the existing root-level `assest/` files and paths unless a deliberate migration is approved.
3. No Google-first experience. Brave is the primary browser; DuckDuckGo is the default search engine.
4. The AI agent must be observable, scoped, permissioned, interruptible, and auditable.
5. Never grant the language model unrestricted root access.
6. Host storage is opt-in and confined to a dedicated `KACS/` directory.
7. Installer must never silently format, repartition, overwrite an OS, or alter boot configuration.
8. Model training is an external development/release pipeline, not an OS feature or user-facing Training Lab.
9. Large optional tools and runtimes should be installed on demand.
10. All security testing must be authorized and within a defined scope.

## Main operating modes
- Live session: temporary session, with optional approved persistence.
- Persistent USB: user data and selected configuration survive reboot.
- Installed system: a conventional installed KACS OS, subject to installer validation.

## AI models
Two packaged student models are planned:
- Lite: Qwen3.5 2B family candidate.
- Pro: Qwen3.5 4B family candidate.

Exact source revisions, license, tokenizer, architecture compatibility, quantization, and hardware performance must be verified before release. The teacher model and training toolchain are not included in the OS image.

## Architecture direction
Kali Live Build + Linux kernel + GRUB2 + systemd; custom desktop shell; Rust privileged system controller; Python agent runtime; llama.cpp-compatible inference only after model compatibility validation; SQLite state; SSE or equivalent typed event stream; Playwright with isolated browser profile.

## Unknowns requiring research
- Exact Kali release/base and Live Build configuration.
- Installer strategy and safe dual-boot integration.
- Desktop shell/window-manager integration.
- Hardware driver coverage, especially Wi-Fi and GPU.
- Final USB partition sizing and ISO size.
- Model artifact compatibility and benchmark results.
- Package names, licenses, and install sizes from Kali repositories.
