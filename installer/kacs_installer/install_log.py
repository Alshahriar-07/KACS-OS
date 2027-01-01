"""Installation logger with secret redaction and optional file output."""

from __future__ import annotations

import re
import threading
from datetime import datetime, timezone
from pathlib import Path

_SECRET_PATTERNS = (
    re.compile(r"(?i)(password|passwd|psk|secret|token)\s*[=:]\s*\S+"),
)


class InstallLogger:
    """Write timestamped installation logs.

    Callers must pass secrets to :meth:`register_secret` and must never pass
    password input through command arguments. Redaction is defense in depth.
    """

    def __init__(self, path: str | Path | None = None, echo: bool = False):
        self.path = Path(path) if path is not None else None
        self.echo = echo
        self._lock = threading.Lock()
        self._secrets: set[str] = set()
        self._handle = None
        self.lines: list[str] = []
        if self.path is not None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self._handle = self.path.open("a", encoding="utf-8")

    def register_secret(self, value: str | None) -> None:
        if value:
            with self._lock:
                self._secrets.add(value)

    def redact(self, text: str) -> str:
        cleaned = text
        with self._lock:
            secrets = [s for s in self._secrets if s]
        # Longest first to avoid partial replacement leaks.
        for secret in sorted(secrets, key=len, reverse=True):
            if secret in cleaned:
                cleaned = cleaned.replace(secret, "***REDACTED***")
        for pattern in _SECRET_PATTERNS:
            cleaned = pattern.sub(lambda m: f"{m.group(1)}=***REDACTED***", cleaned)
        return cleaned

    def _write(self, level: str, message: str) -> None:
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        clean = self.redact(str(message))
        line = f"{stamp} [{level}] {clean}"
        with self._lock:
            self.lines.append(line)
            if self._handle is not None:
                self._handle.write(line + "\n")
                self._handle.flush()
            if self.echo:
                print(line, flush=True)

    def info(self, message: str) -> None:
        self._write("INFO", message)

    def warning(self, message: str) -> None:
        self._write("WARN", message)

    def error(self, message: str) -> None:
        self._write("ERROR", message)

    def debug(self, message: str) -> None:
        self._write("DEBUG", message)

    def command(self, display: str) -> None:
        self._write("CMD", display)

    def close(self) -> None:
        with self._lock:
            if self._handle is not None:
                try:
                    self._handle.flush()
                    self._handle.close()
                except OSError:
                    pass
                self._handle = None
