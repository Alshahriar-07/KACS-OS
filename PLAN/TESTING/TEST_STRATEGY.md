# Test Strategy

## Test layers
- Unit: permission checks, path confinement, parsers, state transitions.
- Integration: agent/runtime/controller, package manager, storage, network.
- System: desktop session, app lifecycle, logging, updates.
- Boot: UEFI, supported legacy mode, USB, persistence.
- Installer: disk detection, dual boot, cancellation, failure recovery.
- AI: tool schema validity, scope enforcement, prompt injection, cancellation, verification.
- Model: provenance, license, compatibility, latency, RAM/VRAM, quality, safety.
- Hardware: device matrix and degraded-mode behavior.
- Security: privilege boundary, IPC authentication, secrets, filesystem confinement.

## Release gates
No release without reproducible build, boot tests, data-preservation tests, security review, package/license manifest, model evaluation report, checksums, and known-issues documentation.
