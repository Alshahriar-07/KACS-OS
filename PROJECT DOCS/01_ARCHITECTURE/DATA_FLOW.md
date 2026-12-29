# Data Flow

Typical task: user intent → task record → plan → policy/scope validation → typed tool request → permission decision → execution → structured result → verification → event timeline → user-facing report.

Secrets must be excluded or redacted from logs. External web content is labeled untrusted and cannot override system policy.
