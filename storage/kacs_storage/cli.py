"""Command-line interface for KACS OS storage management.

Examples:
  python -m storage.kacs_storage status
  python -m storage.kacs_storage --json devices
  python -m storage.kacs_storage mount-plan /dev/sdb1
  python -m storage.kacs_storage mount /dev/sdb1 /mnt/kacs --confirm
  python -m storage.kacs_storage host-access safe-read /dev/sda --confirm
  python -m storage.kacs_storage --state-file /path/permissions.json workspace-create /dev/sda2 /mnt/host --confirm --phrase "ENABLE KACS WORKSPACE"
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path

from . import ui
from .config import PersistenceLayoutConfig
from .models import HostAccessMode, StorageMode
from .safety import (
    ConfirmationRequired,
    DestructiveOperationBlocked,
    LiveMediumProtected,
    PermissionDenied,
    StorageError,
    UnsafeFilesystemError,
)
from .service import StorageService

EXIT_OK = 0
EXIT_FAILURE = 1
EXIT_REFUSED = 2


def _normalize_argv(argv: list[str]) -> list[str]:
    """Move global flags before the subcommand so they work in any position."""
    global_flags: list[str] = []
    rest: list[str] = []
    value_flags = {"--state-file", "--live-medium"}
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg in ("--json", "--verbose"):
            global_flags.append(arg)
            i += 1
        elif arg in value_flags and i + 1 < len(argv):
            global_flags.extend([arg, argv[i + 1]])
            i += 2
        elif any(arg.startswith(flag + "=") for flag in value_flags):
            global_flags.append(arg)
            i += 1
        else:
            rest.append(arg)
            i += 1
    return global_flags + rest


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="kacs-storage",
        description="KACS OS STEP 03 storage management (read-only probes by default; explicit confirmation for actions).",
        epilog="Global flags (--json, --verbose, --state-file, --live-medium) may be placed before or after the command.",
    )
    parser.set_defaults(
        json=False,
        verbose=False,
        state_file=os.environ.get("KACS_STORAGE_STATE") or "",
        live_medium="/run/live/medium",
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    parser.add_argument("--verbose", action="store_true", help="Enable debug logging on stderr")
    parser.add_argument("--state-file", default=os.environ.get("KACS_STORAGE_STATE") or "", help="Permission state file (default: KACS_STORAGE_STATE env)")
    parser.add_argument("--live-medium", default="/run/live/medium", help="Running live medium mount point")
    sub = parser.add_subparsers(dest="command", required=True)

    def add(name: str, **kwargs):
        return sub.add_parser(name, **kwargs)

    add("status", help="Show storage mode, persistence, host permission and devices")
    add("devices", help="List detected storage devices and partitions")
    p = add("device", help="Show one device in detail")
    p.add_argument("path")
    add("persistence", help="Show live persistence status")
    add("permissions", help="Show host-storage permission status")

    p = add("mount-plan", help="Preview the mount policy decision for a partition (no changes)")
    p.add_argument("partition")

    p = add("mount", help="Mount a partition using approved policy (requires --confirm)")
    p.add_argument("partition")
    p.add_argument("mountpoint")
    p.add_argument("--confirm", action="store_true")

    p = add("unmount", help="Unmount a known storage mount point (requires --confirm)")
    p.add_argument("mountpoint")
    p.add_argument("--confirm", action="store_true")

    p = add("host-access", help="Manage explicit host-storage permission")
    host_sub = p.add_subparsers(dest="host_action", required=True)
    hs = host_sub.add_parser("safe-read", help="Grant read-only host access to a device")
    hs.add_argument("device")
    hs.add_argument("--confirm", action="store_true")
    hs.add_argument("--note", default="")
    hw = host_sub.add_parser("workspace", help="Grant KACS Workspace permission (requires phrase)")
    hw.add_argument("device")
    hw.add_argument("--confirm", action="store_true")
    hw.add_argument("--phrase", default=None)
    hw.add_argument("--note", default="")
    hr = host_sub.add_parser("revoke", help="Revoke host access and return to USB Only Mode")
    hr.add_argument("--confirm", action="store_true")

    p = add("workspace-create", help="Create <mount>/KACS/ structure under explicit workspace permission")
    p.add_argument("partition")
    p.add_argument("mountpoint")
    p.add_argument("--confirm", action="store_true")
    p.add_argument("--phrase", default=None)

    p = add("safe-remove", help="Unmount all known partitions on a device and flush data")
    p.add_argument("device")
    p.add_argument("--confirm", action="store_true")

    p = add("eject", help="Eject a removable device after safe removal")
    p.add_argument("device")
    p.add_argument("--confirm", action="store_true")

    p = add("fsck", help="Run read-only filesystem check (fsck -n) on an unmounted partition")
    p.add_argument("partition")
    p.add_argument("--confirm", action="store_true")

    p = add("health", help="Show SMART storage health information for a device")
    p.add_argument("device")

    p = add("capacity-check", help="Validate the 20GB+8GB persistence layout against real capacity")
    p.add_argument("--capacity", default=None, help="Capacity text such as 32G or 64G")
    p.add_argument("--device", default=None, help="Detected device path to validate")
    p.add_argument("--os-gb", type=float, default=None)
    p.add_argument("--persistence-gb", type=float, default=None)
    p.add_argument("--reserve-gb", type=float, default=None)

    p = add("install-targets", help="Read-only installer readiness discovery for STEP 04")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--uefi", dest="uefi_boot", action="store_true", default=None)
    mode.add_argument("--bios", dest="uefi_boot", action="store_false", default=None)
    return parser


def _print_result(args, data, text: str) -> None:
    if args.json:
        print(json.dumps({"ok": True, "data": data}, indent=2, sort_keys=False))
    else:
        print(text)


def _print_error(args, exc: Exception) -> None:
    if isinstance(exc, StorageError):
        payload = {"ok": False, "error": exc.to_dict()}
        message = exc.message
    else:
        payload = {"ok": False, "error": {"code": "STORAGE_ERROR", "message": str(exc), "details": {}}}
        message = str(exc)
    if getattr(args, "json", False):
        print(json.dumps(payload, indent=2))
    else:
        print(f"ERROR [{payload['error']['code']}]: {message}", file=sys.stderr)


def _refused(exc: Exception) -> bool:
    return isinstance(
        exc,
        (ConfirmationRequired, PermissionDenied, DestructiveOperationBlocked, LiveMediumProtected, UnsafeFilesystemError),
    )


def main(argv: list[str] | None = None, *, service: StorageService | None = None) -> int:
    parser = _build_parser()
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    args = parser.parse_args(_normalize_argv(raw_argv))
    if args.verbose:
        logging.basicConfig(level=logging.DEBUG, stream=sys.stderr, format="%(levelname)s %(name)s: %(message)s")

    state_file = Path(args.state_file) if getattr(args, "state_file", "") else None
    svc = service or StorageService(state_file=state_file, live_medium_path=args.live_medium)

    try:
        cmd = args.command
        if cmd == "status":
            snap = svc.get_snapshot()
            _print_result(args, snap.to_dict(), ui.render_overview(snap))
        elif cmd == "devices":
            snap = svc.get_snapshot()
            data = {"devices": [d.to_dict() for d in snap.devices]}
            text = "\n\n".join(ui.render_device(d, snap.host_permission) for d in snap.devices) or ui.render_overview(snap)
            _print_result(args, data, text)
        elif cmd == "device":
            snap, device = svc.resolve_device(args.path)
            _print_result(args, device.to_dict(), ui.render_device(device, snap.host_permission))
        elif cmd == "persistence":
            snap = svc.get_snapshot()
            _print_result(args, snap.persistence.to_dict(), ui.render_persistence(snap))
        elif cmd == "permissions":
            permission = svc.permissions.load()
            _print_result(args, permission.to_dict(), ui.render_permissions(permission))
        elif cmd == "mount-plan":
            plan = svc.plan_mount(args.partition)
            _print_result(args, plan, ui.render_mount_plan(plan))
        elif cmd == "mount":
            result = svc.mount_partition(args.partition, args.mountpoint, confirm=args.confirm)
            _print_result(args, result, ui.render_mount_result(result))
        elif cmd == "unmount":
            result = svc.unmount(args.mountpoint, confirm=args.confirm)
            text = "\n".join([ui.BAR, "KACS OS  //  UNMOUNT COMPLETE", ui.BAR, f"{result['mountpoint']} ({result['partition']}) unmounted.", ui.BAR])
            _print_result(args, result, text)
        elif cmd == "host-access":
            if args.host_action == "safe-read":
                permission = svc.grant_safe_read(args.device, confirm=args.confirm, note=args.note)
            elif args.host_action == "workspace":
                permission = svc.grant_workspace(args.device, confirm=args.confirm, phrase=args.phrase, note=args.note)
            else:
                permission = svc.revoke_host_access(confirm=args.confirm)
            _print_result(args, permission.to_dict(), ui.render_permissions(permission))
        elif cmd == "workspace-create":
            result = svc.create_workspace(args.partition, args.mountpoint, confirm=args.confirm, phrase=args.phrase)
            _print_result(args, result, ui.render_workspace(result))
        elif cmd == "safe-remove":
            result = svc.safe_remove(args.device, confirm=args.confirm)
            _print_result(args, result.to_dict(), ui.render_removal(result.to_dict()))
        elif cmd == "eject":
            result = svc.eject(args.device, confirm=args.confirm)
            text = "\n".join([ui.BAR, "KACS OS  //  EJECT", ui.BAR, f"{result['device']} ejected.", ui.BAR])
            _print_result(args, result, text)
        elif cmd == "fsck":
            result = svc.filesystem_check(args.partition, confirm=args.confirm)
            text = "\n".join([
                ui.BAR, f"KACS OS  //  FILESYSTEM CHECK {result['partition']}", ui.BAR,
                f"Read-only check (fsck -n): clean (exit {result['returncode']}). No repair attempted.", ui.BAR,
            ])
            _print_result(args, result, text)
        elif cmd == "health":
            health = svc.storage_health(args.device)
            _print_result(args, health.to_dict(), ui.render_health(health))
        elif cmd == "capacity-check":
            cfg = PersistenceLayoutConfig.from_env()
            if args.os_gb is not None:
                cfg.main_os_gb = args.os_gb
            if args.persistence_gb is not None:
                cfg.persistence_gb = args.persistence_gb
            if args.reserve_gb is not None:
                cfg.reserve_gb = args.reserve_gb
            validation = svc.validate_layout(capacity=args.capacity, device_path=args.device, config=cfg)
            _print_result(args, validation.to_dict(), ui.render_layout(validation))
        elif cmd == "install-targets":
            targets, summary = svc.installer_targets(uefi_boot=args.uefi_boot)
            data = {"targets": [t.to_dict() for t in targets], "summary": summary}
            _print_result(args, data, ui.render_targets(targets, summary))
        else:  # pragma: no cover - argparse enforces valid commands
            parser.error(f"unknown command: {cmd}")
        return EXIT_OK
    except StorageError as exc:
        _print_error(args, exc)
        return EXIT_REFUSED if _refused(exc) else EXIT_FAILURE
    except ValueError as exc:
        _print_error(args, exc)
        return EXIT_REFUSED


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
