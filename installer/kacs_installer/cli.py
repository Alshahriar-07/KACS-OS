"""Command-line interface for discovery, plan inspection and scripted installs.

The graphical wizard is the primary user interface.  This CLI exists for
diagnostics, accessibility/automation, and tests.  Destructive execution always
requires an explicit confirmation phrase and a password supplied on stdin.
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import sys
import tempfile
import threading
from pathlib import Path

from . import __version__
from .command_runner import CommandRunner
from .discovery import Discovery
from .engine import InstallerEngine
from .errors import InstallerError
from .install_log import InstallLogger
from .model import (
    InstallConfig,
    authorize,
    compute_plan_digest,
    expected_confirmation_phrase,
)
from .validation import validate_config

DEFAULT_LOG = "/var/log/kacs-installer.log"


def _read_config(path: str, password: str = "") -> InstallConfig:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise InstallerError("Configuration file must contain a JSON object")
    return InstallConfig.from_dict(data, password=password)


def _open_log(requested: str | None) -> InstallLogger:
    path = requested or DEFAULT_LOG
    try:
        return InstallLogger(path)
    except OSError as exc:
        fallback = Path(tempfile.gettempdir()) / "kacs-installer.log"
        logger = InstallLogger(fallback)
        logger.warning(f"Could not open log {path}: {exc}; using {fallback}")
        return logger


def _print_disks(result) -> None:
    print(f"Firmware mode: {result.firmware.value.upper()}")
    live = result.live_source
    print(f"Live medium: {live.medium_mount or 'not detected'}; live disk: {live.disk_path or 'none'}")
    print(f"Detected operating systems: {len([o for o in result.os_detection.oses if o.kind in ('windows', 'linux')])}")
    for os_info in result.os_detection.oses:
        print(f"  - {os_info.kind}: {os_info.name} ({os_info.partition_path or os_info.disk_path}) {os_info.version}")
    print()
    for disk in result.disks:
        flags = []
        if disk.is_live_source:
            flags.append("LIVE-MEDIUM (blocked)")
        if disk.readonly:
            flags.append("read-only")
        if not disk.eligible:
            flags.append("ineligible")
        print(
            f"{disk.path}: {disk.kind.label}, {disk.size_bytes / (1024**3):.2f} GiB, "
            f"model={disk.model or 'unknown'}, tran={disk.tran or 'unknown'}, ptable={disk.ptype or 'none'}"
            + (f" [{' ; '.join(flags)}]" if flags else "")
        )
        for part in disk.partitions:
            mp = ", ".join(m for m in part.mountpoints if m)
            print(
                f"    {part.path}: {part.size_bytes / (1024**3):.2f} GiB, fs={part.fstype or 'none'}, "
                f"label={part.label or '-'}, esp={part.is_esp}, mounted={mp or '-'}"
            )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="kacs-installer",
        description="KACS OS STEP 04 installer backend (read-only discovery, plan inspection, scripted installs)",
    )
    parser.add_argument("--version", action="version", version=f"KACS OS installer {__version__}")
    parser.add_argument("--list-disks", action="store_true", help="discover disks, live medium and existing OSes")
    parser.add_argument("--json", dest="json_output", action="store_true", help="emit JSON for --list-disks")
    parser.add_argument("--os-prober", action="store_true", help="additionally consult os-prober during discovery")
    parser.add_argument("--include-loop-devices", action="store_true", help="testing only: include loop devices as virtual disks")
    parser.add_argument("--print-phrase", metavar="CONFIG.json", help="print the confirmation phrase required for a configuration")
    parser.add_argument("--execute-config", metavar="CONFIG.json", help="execute an installation from a JSON configuration")
    parser.add_argument("--confirm", metavar="PHRASE", help="typed confirmation phrase for --execute-config")
    parser.add_argument("--password-stdin", action="store_true", help="read the user password from stdin (never from argv)")
    parser.add_argument("--log", metavar="PATH", help="installation log path (default /var/log/kacs-installer.log)")
    parser.add_argument("--target-root", default="/mnt/kacs-target", help="target mountpoint used during installation")
    parser.add_argument("--source-root", default="/", help="fallback live-root path when no squashfs image is present")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)

    if args.list_disks:
        logger = InstallLogger(None)
        runner = CommandRunner(logger)
        discovery = Discovery(
            runner,
            logger,
            include_loop=args.include_loop_devices,
            include_os=True,
            os_prober=args.os_prober,
        )
        try:
            result = discovery.discover()
        except InstallerError as exc:
            print(f"Discovery failed: {exc}", file=sys.stderr)
            return 1
        if args.json_output:
            print(json.dumps(result.to_public_dict(), indent=2))
        else:
            _print_disks(result)
        return 0

    if args.print_phrase:
        try:
            config = _read_config(args.print_phrase, password="")
            print(expected_confirmation_phrase(config))
            print(f"plan-sha256: {compute_plan_digest(config)}", file=sys.stderr)
        except (OSError, ValueError, InstallerError) as exc:
            print(f"Could not read configuration: {exc}", file=sys.stderr)
            return 1
        return 0

    if args.execute_config:
        if hasattr(os, "geteuid") and os.geteuid() != 0:
            print("Executing an installation requires root privileges (run from the KACS live session).", file=sys.stderr)
            return 1
        if not args.confirm:
            print("--execute-config requires --confirm with the exact confirmation phrase.", file=sys.stderr)
            return 1
        if not args.password_stdin:
            print("--execute-config requires --password-stdin; passwords are never accepted as command arguments.", file=sys.stderr)
            return 1
        password = sys.stdin.readline().rstrip("\r\n")
        logger = _open_log(args.log)
        try:
            config = _read_config(args.execute_config, password=password)
            validate_config(config)
            authorization = authorize(config, args.confirm)
        except (OSError, ValueError, InstallerError) as exc:
            logger.error(f"Configuration rejected before install: {exc}")
            print(f"Configuration rejected: {exc}", file=sys.stderr)
            print(f"Log: {logger.path}", file=sys.stderr)
            logger.close()
            return 1
        logger.register_secret(password)
        runner = CommandRunner(logger)
        discovery = Discovery(
            runner,
            logger,
            include_loop=args.include_loop_devices,
            include_os=True,
            os_prober=True,
        )
        engine = InstallerEngine(
            runner,
            logger,
            discovery=discovery,
            target_root=args.target_root,
            source_root=args.source_root,
        )
        cancel_event = threading.Event()

        def _on_signal(signum, _frame):
            print("\nCancellation requested; stopping at the next safe command boundary...", file=sys.stderr)
            cancel_event.set()

        for sig in (signal.SIGINT, signal.SIGTERM):
            try:
                signal.signal(sig, _on_signal)
            except (ValueError, OSError):
                pass

        def _progress(event):
            if event.status == "start" or event.status == "done" or event.status in ("error", "cancelled"):
                line = f"[{event.overall_percent:5.1f}%] {event.stage}: {event.message}"
                print(line, file=sys.stderr, flush=True)
                logger.info(f"{event.stage} {event.status}: {event.message}")

        result = engine.install(
            config,
            authorization,
            cancel_event=cancel_event,
            progress_callback=_progress,
        )
        print(json.dumps(result.to_dict(), indent=2))
        if result.verification is not None:
            for check in result.verification.checks:
                status = "PASS" if check.ok else "FAIL"
                print(f"  [{status}] {check.name}: {check.detail}", file=sys.stderr)
        if result.success:
            print(f"Installation completed successfully. Log: {result.log_path}", file=sys.stderr)
        else:
            print(f"Installation FAILED: {result.error}", file=sys.stderr)
            print(f"Log: {result.log_path}", file=sys.stderr)
        logger.close()
        return 0 if result.success else 1

    _build_parser().print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
