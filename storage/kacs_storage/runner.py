"""Command execution abstraction used by storage probes and operations.

Tests inject fake runners so policy and command construction can be verified
without touching real disks. This module never performs destructive operations.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from typing import Protocol, Sequence


@dataclass
class CommandResult:
    args: list[str]
    returncode: int
    stdout: str = ""
    stderr: str = ""


class CommandRunner(Protocol):
    def run(self, args: Sequence[str], *, timeout: float = 20.0) -> CommandResult: ...


class SubprocessRunner:
    def __init__(self, timeout: float = 20.0):
        self.timeout = timeout

    def run(self, args: Sequence[str], *, timeout: float | None = None) -> CommandResult:
        argv = [str(a) for a in args]
        try:
            completed = subprocess.run(
                argv,
                capture_output=True,
                text=True,
                timeout=timeout or self.timeout,
                check=False,
            )
            return CommandResult(
                args=argv,
                returncode=completed.returncode,
                stdout=completed.stdout or "",
                stderr=completed.stderr or "",
            )
        except FileNotFoundError as exc:
            return CommandResult(args=argv, returncode=127, stderr=str(exc))
        except subprocess.TimeoutExpired as exc:
            return CommandResult(args=argv, returncode=124, stderr=f"timeout: {exc}")
