# Threat Model

## Assets
User files, research projects, credentials, scope definitions, evidence, persistence, model artifacts, host partitions, and system integrity.

## Threats
Malicious packages; prompt injection; malformed tool calls; agent overreach; host filesystem corruption; installer disk-selection errors; secret leakage; tampered model artifacts; unsafe network defaults.

## Controls
Least privilege, typed APIs, deterministic scope checks, isolated browser profile, read-only host mounts, path confinement, artifact verification, encrypted secrets, redacted logs, explicit destructive-action approval, reproducible builds, and tests.

Residual risk remains and must be documented.
