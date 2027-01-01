"""Subprocess wrapper with logging, redaction, timeouts and cancellation."""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import threading
import time
from dataclasses import dataclass, field

from .errors import CancelledError, CommandError


@dataclass
class CommandResult:
    args: list[str]
    returncode: int
    stdout: str = ""
    stderr: str = ""
    duration_s: float = 0.0
    redacted_command: str = ""


class CommandRunner:
    """Run system commands through one controlled, testable interface."""

    def __init__(self, logger=None, dry_run: bool = False):
        self.logger = logger
        self.dry_run = dry_run
        # Optional installation-wide cancellation event.  Callers may override
        # it per command; long-running commands are terminated on cancellation.
        self.default_cancel_event = None

    @staticmethod
    def which(program: str) -> str | None:
        return shutil.which(program)

    def _display_command(self, args: list[str], redact_values: tuple[str, ...] = ()) -> str:
        shown = [str(a) for a in args]
        for secret in redact_values:
            if not secret:
                continue
            shown = ["***REDACTED***" if a == secret else a.replace(secret, "***REDACTED***") for a in shown]
        if self.logger is not None:
            shown = [self.logger.redact(a) for a in shown]
        return " ".join(shlex.quote(a) for a in shown)

    def run(
        self,
        args: list[str],
        *,
        check: bool = True,
        input_text: str | None = None,
        timeout: float | None = 600.0,
        cwd: str | None = None,
        env: dict[str, str] | None = None,
        cancel_event: threading.Event | None = None,
        redact_values: tuple[str, ...] = (),
        log_command: bool = True,
    ) -> CommandResult:
        cmd = [str(a) for a in args]
        cancel_event = cancel_event if cancel_event is not None else self.default_cancel_event
        display = self._display_command(cmd, redact_values)
        if self.logger is not None and log_command:
            self.logger.command(display)

        if cancel_event is not None and cancel_event.is_set():
            raise CancelledError("Installation cancelled before command started")

        if self.dry_run:
            return CommandResult(cmd, 0, "", "", 0.0, display)

        merged_env = os.environ.copy()
        merged_env.setdefault("LC_ALL", "C")
        merged_env.setdefault("LANG", "C")
        if env:
            merged_env.update(env)

        started = time.monotonic()
        try:
            proc = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE if input_text is not None else subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                cwd=cwd,
                env=merged_env,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
        except FileNotFoundError as exc:
            raise CommandError(f"Required program not found: {cmd[0]} ({display})") from exc
        except OSError as exc:
            raise CommandError(f"Could not start command: {display}: {exc}") from exc

        out_parts: list[str] = []
        err_parts: list[str] = []

        def _reader(pipe, sink: list[str]) -> None:
            try:
                for line in pipe:
                    sink.append(line)
            except Exception:
                pass
            finally:
                try:
                    pipe.close()
                except Exception:
                    pass

        t_out = threading.Thread(target=_reader, args=(proc.stdout, out_parts), daemon=True)
        t_err = threading.Thread(target=_reader, args=(proc.stderr, err_parts), daemon=True)
        t_out.start()
        t_err.start()

        if input_text is not None and proc.stdin is not None:
            try:
                proc.stdin.write(input_text)
                proc.stdin.flush()
                proc.stdin.close()
            except OSError:
                pass

        timed_out = False
        while proc.poll() is None:
            if cancel_event is not None and cancel_event.is_set():
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)
                t_out.join(timeout=2)
                t_err.join(timeout=2)
                raise CancelledError(f"Command cancelled: {display}")
            if timeout is not None and (time.monotonic() - started) > timeout:
                timed_out = True
                proc.kill()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    pass
                break
            time.sleep(0.03)

        t_out.join(timeout=5)
        t_err.join(timeout=5)
        duration = time.monotonic() - started
        result = CommandResult(
            args=cmd,
            returncode=proc.returncode if proc.returncode is not None else -1,
            stdout="".join(out_parts),
            stderr="".join(err_parts),
            duration_s=duration,
            redacted_command=display,
        )
        if timed_out:
            raise CommandError(f"Command timed out after {timeout}s: {display}", result)
        if check and result.returncode != 0:
            tail = (result.stderr or result.stdout).strip()[-2000:]
            raise CommandError(
                f"Command failed (exit {result.returncode}): {display}\n{tail}",
                result,
            )
        return result
