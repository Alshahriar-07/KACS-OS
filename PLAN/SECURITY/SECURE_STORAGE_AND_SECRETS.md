# Secure Storage and Secrets

Use LUKS2 for encrypted persistence where supported. Use an OS credential store or dedicated encrypted vault for API tokens and credentials. Do not store secrets in plaintext config, command history, browser logs, crash dumps, or telemetry.

Redact tokens and sensitive values from event payloads. Provide explicit export and deletion controls. Backups must preserve encryption and access-control expectations.
