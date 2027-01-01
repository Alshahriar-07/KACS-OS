"""Controlled mount, unmount, safe-removal, health and filesystem-check operations.

No destructive operations exist here: no formatting, partitioning, resizing,
overwriting, or bootloader modification. Every mutating call requires explicit
confirmation and uses an injectable command runner for testability/auditing.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .models import MountDecision, Partition, StorageDevice, StorageHealth
from .runner import CommandRunner, CommandResult, SubprocessRunner
from .safety import (
    ConfirmationRequired,
    DestructiveOperationBlocked,
    DestructiveOperationGuard,
    LiveMediumProtected,
    OperationFailed,
    PermissionDenied,
    protect_running_live_medium,
    require_confirmation,
)


@dataclass
class SafeRemovalResult:
    device_path: str
    unmounted: list[str] = field(default_factory=list)
    synced: bool = False
    success: bool = False
    messages: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "device_path": self.device_path,
            "unmounted": self.unmounted,
            "synced": self.synced,
            "success": self.success,
            "messages": self.messages,
        }


def parse_smartctl_json(text: str) -> StorageHealth | None:
    try:
        data = json.loads(text or "{}")
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict):
        return None
    device = str((data.get("device") or {}).get("name") or "")
    status = "unknown"
    summary = ""
    details: dict = {}
    smart = data.get("smart_status")
    if isinstance(smart, dict) and "passed" in smart:
        passed = bool(smart.get("passed"))
        status = "ok" if passed else "failing"
        summary = "SMART overall assessment passed." if passed else "SMART overall assessment FAILED."
    elif data.get("smartctl", {}).get("exit_status"):
        summary = "SMART data unavailable (device or controller may not expose SMART)."
    else:
        summary = "SMART data parsed; overall status not reported."
    temp = data.get("temperature")
    if isinstance(temp, dict) and "current" in temp:
        details["temperature_c"] = temp.get("current")
    power = data.get("power_on_time")
    if isinstance(power, dict) and "hours" in power:
        details["power_on_hours"] = power.get("hours")
    for key in ("model_name", "serial_number", "firmware_version", "user_capacity"):
        if key in data:
            details[key] = data[key]
    return StorageHealth(device=device, status=status, summary=summary, details=details)


class StorageOperations:
    def __init__(self, runner: CommandRunner | None = None):
        self.runner = runner or SubprocessRunner()
        self.guard = DestructiveOperationGuard()

    def mount(
        self,
        partition: Partition,
        mountpoint: str | Path,
        decision: MountDecision,
        *,
        confirm: bool = False,
    ) -> CommandResult:
        require_confirmation(confirm, "Mounting storage")
        if not decision.allowed:
            raise PermissionDenied(decision.reason or "Mount is not permitted by storage policy.")
        if partition.is_running_medium:
            raise LiveMediumProtected("Refusing to mount the running live medium as general storage.")
        if not str(partition.path).startswith("/dev/"):
            raise OperationFailed(f"Refusing non-device path: {partition.path}")
        target = Path(mountpoint)
        if not target.exists() or not target.is_dir():
            raise OperationFailed(
                f"Mount point does not exist: {target}. KACS does not silently create mount points."
            )
        if target.is_symlink():
            raise PermissionDenied("Mount point must not be a symbolic link.")
        if not decision.read_only:
            if not decision.requires_workspace:
                raise PermissionDenied("Writable mounts require explicit KACS Workspace permission.")
        opts = ",".join(decision.options)
        args = ["mount", "-o", opts, partition.path, str(target)]
        result = self.runner.run(args, timeout=30.0)
        if result.returncode != 0:
            detail = (result.stderr or result.stdout).strip() or f"exit code {result.returncode}"
            raise OperationFailed(f"Mount failed for {partition.path}: {detail}", details={"args": args})
        return result

    def unmount(
        self,
        mountpoint: str | Path,
        *,
        confirm: bool = False,
        running_medium_path: str = "",
    ) -> CommandResult:
        require_confirmation(confirm, "Unmounting storage")
        target = Path(mountpoint)
        protected = {Path("/"), Path("/proc"), Path("/sys"), Path("/dev"), Path("/run"), Path("/boot")}
        resolved = target.resolve() if target.exists() else target
        if resolved in protected or str(target) in {str(p) for p in protected}:
            raise PermissionDenied(f"Refusing to unmount protected system mount point: {target}")
        if running_medium_path and (
            str(target) == running_medium_path or running_medium_path.startswith(str(target).rstrip("/") + "/")
        ):
            raise LiveMediumProtected(f"Refusing to unmount running live medium mount: {target}")
        args = ["umount", str(target)]
        result = self.runner.run(args, timeout=30.0)
        if result.returncode != 0:
            detail = (result.stderr or result.stdout).strip() or f"exit code {result.returncode}"
            raise OperationFailed(
                f"Unmount failed for {target}: {detail}. KACS does not force lazy unmounts.",
                details={"args": args},
            )
        return result

    def safe_remove(
        self,
        device: StorageDevice,
        *,
        confirm: bool = False,
        running_medium_path: str = "",
    ) -> SafeRemovalResult:
        require_confirmation(confirm, "Safe removal")
        if device.path == running_medium_path or any(p.is_running_medium for p in device.partitions):
            raise LiveMediumProtected(
                f"Refusing to remove {device.path}: it hosts the running live system."
            )
        result = SafeRemovalResult(device_path=device.path)
        for part in device.partitions:
            if not part.mounted:
                continue
            if part.is_running_medium:
                raise LiveMediumProtected(f"Refusing to unmount running live medium partition {part.path}.")
            args = ["umount", part.mountpoint]
            res = self.runner.run(args, timeout=30.0)
            if res.returncode != 0:
                detail = (res.stderr or res.stdout).strip() or f"exit code {res.returncode}"
                result.messages.append(f"Could not unmount {part.mountpoint}: {detail}")
                result.success = False
                return result
            result.unmounted.append(part.mountpoint)
        sync_res = self.runner.run(["sync"], timeout=30.0)
        if sync_res.returncode != 0:
            result.messages.append("sync failed: " + ((sync_res.stderr or sync_res.stdout).strip() or f"exit code {sync_res.returncode}"))
            result.success = False
            return result
        result.synced = True
        result.success = True
        result.messages.append(f"{device.path} is unmounted and data is flushed; it is safe to detach.")
        return result

    def eject(
        self,
        device_path: str,
        *,
        confirm: bool = False,
        running_medium_path: str = "",
    ) -> CommandResult:
        require_confirmation(confirm, "Ejecting storage device")
        protect_running_live_medium(device_path, running_medium_path, "eject")
        args = ["eject", device_path]
        result = self.runner.run(args, timeout=20.0)
        if result.returncode != 0:
            detail = (result.stderr or result.stdout).strip() or f"exit code {result.returncode}"
            raise OperationFailed(f"Eject failed for {device_path}: {detail}", details={"args": args})
        return result

    def check_filesystem(self, partition: Partition, *, confirm: bool = False) -> CommandResult:
        """Read-only filesystem check (`fsck -n`); never repairs or formats."""
        require_confirmation(confirm, "Filesystem health check")
        if partition.is_running_medium:
            raise LiveMediumProtected("Refusing filesystem check on the running live medium.")
        if partition.mounted:
            raise OperationFailed(
                f"Refusing to run fsck on mounted filesystem {partition.path} ({partition.mountpoint})."
            )
        if not partition.fstype:
            raise OperationFailed(f"No filesystem type detected for {partition.path}.")
        args = ["fsck", "-n", partition.path]
        result = self.runner.run(args, timeout=120.0)
        # fsck exit codes 0 = clean, 1 = errors corrected (not possible with -n), >1 = errors/unusable.
        if result.returncode not in (0,):
            detail = (result.stderr or result.stdout).strip() or f"exit code {result.returncode}"
            raise OperationFailed(
                f"Filesystem check reported issues for {partition.path}: {detail}. Read-only check only; no repair was attempted.",
                details={"args": args, "returncode": result.returncode},
            )
        return result

    def storage_health(self, device_path: str) -> StorageHealth:
        result = self.runner.run(["smartctl", "-H", "-j", device_path], timeout=20.0)
        if result.returncode == 127:
            return StorageHealth(
                device=device_path,
                status="unknown",
                summary="smartctl is unavailable; storage health cannot be verified on this host.",
            )
        parsed = parse_smartctl_json(result.stdout)
        if parsed is not None:
            parsed.device = parsed.device or device_path
            if result.returncode != 0 and parsed.status == "unknown":
                parsed.summary = f"SMART probe returned exit code {result.returncode}: " + ((result.stderr or result.stdout).strip()[:200])
            return parsed
        return StorageHealth(
            device=device_path,
            status="unknown",
            summary="SMART output could not be parsed; no health claim is made.",
        )


__all__ = [
    "SafeRemovalResult",
    "StorageOperations",
    "CommandResult",
    "ConfirmationRequired",
    "DestructiveOperationBlocked",
]
