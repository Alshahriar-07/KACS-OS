# Updates and Recovery

Define separate update channels for immutable OS image, packages, desktop shell, agent runtime, and model artifacts. Updates must be signed or otherwise cryptographically verified, atomic where possible, and recoverable.

Recovery design should include bootable fallback, previous known-good system state, persistence backup, integrity checks, and clear user-facing error messages. Never automatically delete user project data to recover system space.
