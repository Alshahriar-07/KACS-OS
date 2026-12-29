# Threat Model

## Assets
User data, project scope, credentials, model artifacts, host partitions, persistence volume, audit logs, and system integrity.

## Threats
- Malicious or compromised packages.
- Prompt injection in web pages, documents, and tool output.
- Agent overreach or malformed tool calls.
- Host filesystem corruption or accidental writes.
- Installer disk-selection mistakes.
- Credential leakage in logs or browser state.
- Model artifact tampering.
- Network exposure and unsafe default services.

## Controls
Least privilege, typed tool APIs, scope enforcement, isolated browser profile, read-only host mounts, path confinement, signed/hashed artifacts, encrypted secrets, audit events, explicit destructive-action approval, and reproducible release checks.

## Residual risk
No control removes all risk. Document known limitations and test failure modes.
