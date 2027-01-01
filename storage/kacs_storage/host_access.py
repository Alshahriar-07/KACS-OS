"""Controlled host-storage access and KACS workspace management.

Default policy is USB-only: internal/host partitions are not mounted.
Safe Host Access requires explicit permission and mounts host partitions read-only.
The KACS workspace mode requires a second explicit confirmation and only creates
directories inside <mountpoint>/KACS/ after filesystem safety checks pass.

NOTE: kernel-level write confinement beyond this API remains OQ-007; see storage
documentation for the security limitation. This module never creates a directory
silently and never touches system/EFI/boot/user files.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .models import FilesystemSafety, HostAccessMode, HostPermission, MountDecision, Partition, StorageDevice, DeviceKind
from .safety import (
    ConfirmationRequired,
    PermissionDenied,
    StorageError,
    UnsafeFilesystemError,
    WORKSPACE_PHRASE,
    require_confirmation,
    require_phrase,
)

WORKSPACE_DIR_NAME = "KACS"
WORKSPACE_DIRS: tuple[str, ...] = (
    "Applications",
    "Models",
    "Projects",
    "Cache",
    "Downloads",
    "UserData",
)


def default_mount_options(read_only: bool) -> list[str]:
    if read_only:
        return ["ro", "nosuid", "nodev", "noexec"]
    return ["rw", "nosuid", "nodev"]


class HostAccessManager:
    def __init__(self, state_file: Path | None = None):
        self.state_file = state_file

    def load(self) -> HostPermission:
        if self.state_file is None or not self.state_file.exists():
            return HostPermission()
        try:
            data = json.loads(self.state_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise StorageError(f"Could not read host-permission state: {exc}") from exc
        try:
            mode = HostAccessMode(data.get("mode", HostAccessMode.USB_ONLY.value))
        except ValueError:
            mode = HostAccessMode.USB_ONLY
        paths = [str(p) for p in data.get("device_paths", []) if isinstance(p, str)]
        return HostPermission(
            mode=mode,
            device_paths=paths,
            approved_at=str(data.get("approved_at", "")),
            note=str(data.get("note", "")),
        )

    def _save(self, permission: HostPermission) -> None:
        if self.state_file is None:
            raise StorageError("No permission state file configured; permission cannot be persisted.")
        payload = {
            "mode": permission.mode.value,
            "device_paths": permission.device_paths,
            "approved_at": permission.approved_at,
            "note": permission.note,
        }
        try:
            self.state_file.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.state_file.with_name(self.state_file.name + ".tmp")
            tmp.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            tmp.replace(self.state_file)
        except OSError as exc:
            raise StorageError(f"Could not save host-permission state: {exc}") from exc

    def revoke(self, *, confirm: bool = False) -> HostPermission:
        require_confirmation(confirm, "Revoking host access")
        permission = HostPermission()
        self._save(permission)
        return permission

    def grant_safe_read(self, device_path: str, *, confirm: bool = False, note: str = "") -> HostPermission:
        require_confirmation(confirm, "Granting Safe Host Access (read-only)")
        if not device_path.startswith("/dev/"):
            raise StorageError("Host access device path must start with /dev/.")
        permission = HostPermission(
            mode=HostAccessMode.SAFE_READ,
            device_paths=[device_path],
            approved_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            note=note[:200],
        )
        self._save(permission)
        return permission

    def grant_workspace(
        self,
        device_path: str,
        *,
        confirm: bool = False,
        phrase: str | None = None,
        note: str = "",
    ) -> HostPermission:
        require_confirmation(confirm, "Granting KACS Workspace host access")
        require_phrase(phrase, WORKSPACE_PHRASE, "Granting KACS Workspace host access")
        if not device_path.startswith("/dev/"):
            raise StorageError("Host access device path must start with /dev/.")
        permission = HostPermission(
            mode=HostAccessMode.WORKSPACE,
            device_paths=[device_path],
            approved_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            note=note[:200],
        )
        self._save(permission)
        return permission

    def decide_mount(
        self,
        partition: Partition,
        device: StorageDevice | None,
        permission: HostPermission,
        fs_safety: FilesystemSafety | None = None,
    ) -> MountDecision:
        if partition.is_running_medium:
            return MountDecision(False, "", [], "Refusing to mount or treat the running live medium as general storage.")
        if not partition.fstype:
            return MountDecision(False, "", [], "Partition has no detectable filesystem.")

        from .fs_safety import filesystem_compatibility

        compat = filesystem_compatibility(partition.fstype)
        if not compat["readable"]:
            return MountDecision(False, "", [], f"Filesystem {partition.fstype or 'unknown'} is not supported for mounting.")

        is_host = partition.is_host_storage or (device is not None and device.kind == DeviceKind.HOST_STORAGE)
        allowed_device = permission.allows(partition.path) or (device is not None and permission.allows(device.path))
        safety = fs_safety or FilesystemSafety(
            safe_for_write=bool(compat["workspace_writable"]),
            state="safe" if compat["workspace_writable"] else "read_only",
            issues=[] if compat["workspace_writable"] else [f"{partition.fstype} is read-only in KACS policy."],
        )

        if is_host:
            if not permission.host_access_granted:
                return MountDecision(
                    False, "", [],
                    "USB Only Mode is active. Grant explicit Safe Host Access before mounting host/internal storage.",
                )
            if not allowed_device:
                return MountDecision(
                    False, "", [],
                    f"Host access permission does not include {partition.path} ({device.path if device else 'unknown device'}).",
                )
            if permission.mode == HostAccessMode.WORKSPACE and safety.safe_for_write:
                return MountDecision(
                    True, "rw", default_mount_options(False),
                    "Explicit KACS Workspace permission granted; writes are restricted by the storage API to <mount>/KACS/.",
                    requires_workspace=True,
                )
            reason = "Safe Host Access: host partition is read-only by default."
            if safety.issues:
                reason += " " + " ".join(safety.issues)
            return MountDecision(True, "ro", default_mount_options(True), reason)

        # External/USB partitions that are not the running live medium.
        if permission.mode == HostAccessMode.WORKSPACE and allowed_device and safety.safe_for_write:
            return MountDecision(
                True, "rw", default_mount_options(False),
                "Explicit KACS Workspace permission granted for this external device.",
                requires_workspace=True,
            )
        reason = "External storage is mounted read-only by default."
        if not safety.safe_for_write and safety.issues:
            reason += " " + " ".join(safety.issues)
        return MountDecision(True, "ro", default_mount_options(True), reason)


@dataclass
class WorkspaceCreation:
    root: str
    created: list[str] = field(default_factory=list)
    existed: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"root": self.root, "created": self.created, "existed": self.existed}


def workspace_root(mount_root: Path) -> Path:
    return mount_root / WORKSPACE_DIR_NAME


def validate_workspace_path(mount_root: Path, relative: str | Path) -> Path:
    rel = Path(relative)
    raw = str(relative)
    if rel.is_absolute() or raw.startswith(("/", "\\")) or any(part == ".." for part in rel.parts):
        raise PermissionDenied("Workspace path must be relative and must not contain '..'.")
    root = workspace_root(mount_root)
    resolved_root = root.resolve()
    candidate = (root / rel).resolve()
    try:
        candidate.relative_to(resolved_root)
    except ValueError as exc:
        raise PermissionDenied("Path escapes the KACS workspace directory.") from exc
    return candidate


def create_workspace(
    mount_root: Path,
    *,
    device_path: str,
    permission: HostPermission,
    fs_safety: FilesystemSafety,
    confirm: bool = False,
    phrase: str | None = None,
) -> WorkspaceCreation:
    require_confirmation(confirm, "Creating the KACS workspace")
    require_phrase(phrase, WORKSPACE_PHRASE, "Creating the KACS workspace")
    if permission.mode != HostAccessMode.WORKSPACE:
        raise PermissionDenied("KACS Workspace creation requires the explicit 'workspace' host-access permission.")
    if not (permission.allows(device_path) or any(permission.allows(p) for p in [device_path])):
        raise PermissionDenied(f"Host access permission does not include {device_path}.")
    if not fs_safety.safe_for_write:
        raise UnsafeFilesystemError(
            "Refusing writable workspace creation: " + ("; ".join(fs_safety.issues) or f"filesystem state is {fs_safety.state}")
        )
    if not mount_root.exists() or not mount_root.is_dir():
        raise StorageError(f"Mount root does not exist: {mount_root}. Mount it read-only/approved first; mount points are not created silently.")
    if mount_root.is_symlink():
        raise PermissionDenied("Mount root must not be a symbolic link.")

    root = workspace_root(mount_root)
    if root.exists() and root.is_symlink():
        raise PermissionDenied("KACS workspace path must not be a symbolic link.")
    resolved_mount = mount_root.resolve()
    resolved_root = root.resolve() if root.exists() else (resolved_mount / WORKSPACE_DIR_NAME)
    try:
        resolved_root.relative_to(resolved_mount)
    except ValueError as exc:
        raise PermissionDenied("KACS workspace escapes the host mount.") from exc

    result = WorkspaceCreation(root=str(root))
    targets = [root] + [root / name for name in WORKSPACE_DIRS]
    # Preflight every target before creating anything, so a symlink/file
    # conflict never leaves a partially created workspace behind.
    for target in targets:
        if target.exists() or target.is_symlink():
            if target.is_symlink():
                raise PermissionDenied(f"Workspace path must not be a symbolic link: {target}")
            if not target.is_dir():
                raise StorageError(f"Workspace path exists but is not a directory: {target}")
            target.resolve().relative_to(resolved_mount)
    for target in targets:
        if target.exists():
            result.existed.append(str(target))
        else:
            target.mkdir()
            result.created.append(str(target))
    return result
