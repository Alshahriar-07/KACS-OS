"""High-level storage service used by the terminal UI and future KACS UI/installer."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Callable

from .config import PersistenceLayoutConfig, parse_capacity_text
from .detection import StorageDetector, default_free_space, default_read_text
from .fs_safety import UnsafeFilesystemChecker
from .host_access import HostAccessManager, create_workspace, validate_workspace_path
from .installer_readiness import discover_install_targets, summarize_targets
from .models import (
    DeviceKind,
    FilesystemSafety,
    HostAccessMode,
    HostPermission,
    InstallTarget,
    LayoutValidation,
    MountDecision,
    Partition,
    StorageDevice,
    StorageHealth,
    StorageSnapshot,
)
from .operations import SafeRemovalResult, StorageOperations
from .runner import CommandRunner, CommandResult
from .safety import (
    LiveMediumProtected,
    OperationFailed,
    PermissionDenied,
    ProbeError,
    StorageError,
    WORKSPACE_PHRASE,
    protect_running_live_medium,
    targets_running_medium,
)

logger = logging.getLogger("kacs.storage")


class StorageService:
    def __init__(
        self,
        *,
        runner: CommandRunner | None = None,
        state_file: Path | None = None,
        read_text: Callable[[str], str] = default_read_text,
        free_space: Callable[[str], int | None] = default_free_space,
        conf_reader: Callable[[str], str | None] | None = None,
        live_medium_path: str = "/run/live/medium",
        detector: StorageDetector | None = None,
        permissions: HostAccessManager | None = None,
        operations: StorageOperations | None = None,
        fs_checker: UnsafeFilesystemChecker | None = None,
    ):
        self.detector = detector or StorageDetector(
            runner,
            read_text=read_text,
            free_space=free_space,
            conf_reader=conf_reader,
            live_medium_path=live_medium_path,
        )
        self.permissions = permissions or HostAccessManager(state_file)
        self.operations = operations or StorageOperations(runner)
        self.fs_checker = fs_checker or UnsafeFilesystemChecker(runner)
        self.snapshot: StorageSnapshot | None = None

    # ---- discovery -----------------------------------------------------
    def refresh(self) -> StorageSnapshot:
        permission = self.permissions.load()
        self.snapshot = self.detector.detect(permission)
        logger.info("storage probe: mode=%s devices=%d", self.snapshot.mode.value, len(self.snapshot.devices))
        return self.snapshot

    def get_snapshot(self) -> StorageSnapshot:
        return self.snapshot if self.snapshot is not None else self.refresh()

    def resolve_partition(self, path: str) -> tuple[StorageSnapshot, StorageDevice, Partition]:
        snapshot = self.get_snapshot()
        partition = snapshot.find_partition(path)
        if partition is None:
            raise StorageError(f"Partition not found in current storage snapshot: {path}")
        device = snapshot.find_device_for_path(path)
        if device is None:
            raise StorageError(f"Parent device not found for partition: {path}")
        return snapshot, device, partition

    def resolve_device(self, path: str) -> tuple[StorageSnapshot, StorageDevice]:
        snapshot = self.get_snapshot()
        device = snapshot.find_device_for_path(path)
        if device is None:
            raise StorageError(f"Storage device not found in current storage snapshot: {path}")
        return snapshot, device

    # ---- mount / unmount / removal ------------------------------------
    def plan_mount(self, partition_path: str) -> dict:
        snapshot, device, partition = self.resolve_partition(partition_path)
        permission = snapshot.host_permission
        safety = self.fs_checker.check(partition.path, partition.fstype)
        if partition.is_running_medium:
            decision = MountDecision(
                False, "", [], "Refusing to mount the running live medium as general storage.",
            )
        else:
            decision = self.permissions.decide_mount(partition, device, permission, safety)
        return {
            "partition": partition.to_dict(),
            "device": device.to_dict(),
            "filesystem_safety": safety.to_dict(),
            "decision": decision.to_dict(),
            "host_permission": permission.to_dict(),
        }

    def mount_partition(
        self,
        partition_path: str,
        mountpoint: str | Path,
        *,
        confirm: bool = False,
    ) -> dict:
        _, _, partition = self.resolve_partition(partition_path)
        permission = self.permissions.load()
        if self.snapshot is not None:
            self.snapshot.host_permission = permission
        device = self.snapshot.find_device_for_path(partition_path) if self.snapshot else None
        safety = self.fs_checker.check(partition.path, partition.fstype)
        if partition.is_running_medium:
            raise LiveMediumProtected("Refusing to mount the running live medium as general storage.")
        assert device is not None
        decision = self.permissions.decide_mount(partition, device, permission, safety)
        if not decision.allowed:
            raise PermissionDenied(decision.reason)
        result = self.operations.mount(partition, mountpoint, decision, confirm=confirm)
        logger.info("mounted %s at %s (%s)", partition.path, mountpoint, decision.mode)
        return {
            "partition": partition.path,
            "mountpoint": str(mountpoint),
            "mode": decision.mode,
            "options": decision.options,
            "reason": decision.reason,
            "returncode": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
        }

    def unmount(self, mountpoint: str | Path, *, confirm: bool = False) -> dict:
        snapshot = self.get_snapshot()
        target = str(mountpoint)
        mounted = [p for p in snapshot.all_partitions() if p.mountpoint == target]
        if not mounted:
            raise OperationFailed(f"Mount point is not a recognised storage mount in the current snapshot: {target}")
        partition = mounted[0]
        if partition.is_running_medium or targets_running_medium(target, snapshot.running_medium_path):
            raise LiveMediumProtected(f"Refusing to unmount running live medium mount: {target}")
        if snapshot.mode.value == "installed" and partition.contains_os:
            raise PermissionDenied(f"Refusing to unmount the installed OS filesystem: {target}")
        result = self.operations.unmount(target, confirm=confirm, running_medium_path=snapshot.running_medium_path)
        logger.info("unmounted %s", target)
        return {"mountpoint": target, "partition": partition.path, "returncode": result.returncode}

    def safe_remove(self, device_path: str, *, confirm: bool = False) -> SafeRemovalResult:
        snapshot, device = self.resolve_device(device_path)
        if device.kind == DeviceKind.INSTALLED_OS_DISK and not device.removable:
            raise PermissionDenied(f"Refusing to remove installed OS disk: {device.path}")
        result = self.operations.safe_remove(
            device,
            confirm=confirm,
            running_medium_path=snapshot.running_medium_path,
        )
        logger.info("safe remove %s success=%s", device_path, result.success)
        return result

    def eject(self, device_path: str, *, confirm: bool = False) -> dict:
        snapshot, device = self.resolve_device(device_path)
        if any(p.is_running_medium for p in device.partitions):
            raise LiveMediumProtected(f"Refusing to eject {device.path}: it hosts the running live medium.")
        protect_running_live_medium(device.path, snapshot.running_medium_path, "eject")
        result = self.operations.eject(device.path, confirm=confirm, running_medium_path=snapshot.running_medium_path)
        logger.info("ejected %s", device.path)
        return {"device": device.path, "returncode": result.returncode, "stdout": result.stdout}

    # ---- health / layout / installer ----------------------------------
    def filesystem_check(self, partition_path: str, *, confirm: bool = False) -> dict:
        _, _, partition = self.resolve_partition(partition_path)
        result = self.operations.check_filesystem(partition, confirm=confirm)
        logger.info("filesystem check ok %s", partition.path)
        return {
            "partition": partition.path,
            "fstype": partition.fstype,
            "read_only_check": True,
            "returncode": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
        }

    def storage_health(self, device_path: str) -> StorageHealth:
        _, device = self.resolve_device(device_path)
        health = self.operations.storage_health(device.path)
        logger.info("health probe %s: %s", device.path, health.status)
        return health

    def validate_layout(
        self,
        *,
        capacity: str | None = None,
        device_path: str | None = None,
        config: PersistenceLayoutConfig | None = None,
    ) -> LayoutValidation:
        cfg = config or PersistenceLayoutConfig.from_env()
        if capacity is not None:
            total = parse_capacity_text(capacity)
        elif device_path is not None:
            _, device = self.resolve_device(device_path)
            total = device.size_bytes
        else:
            raise StorageError("Provide --capacity (for example 32G, 64G) or --device to validate layout capacity.")
        return cfg.validate_capacity(total)

    def installer_targets(self, *, uefi_boot: bool | None = None) -> tuple[list[InstallTarget], dict]:
        snapshot = self.get_snapshot()
        targets = discover_install_targets(snapshot, uefi_boot=uefi_boot)
        return targets, summarize_targets(targets)

    # ---- host permissions / workspace ---------------------------------
    def _validate_permission_target(self, path: str) -> None:
        snapshot, device = self.resolve_device(path)
        if any(p.is_running_medium for p in device.partitions) or device.path == snapshot.running_medium_path:
            raise LiveMediumProtected(f"Host access cannot be granted for the running live medium: {path}")

    def grant_safe_read(self, device_path: str, *, confirm: bool = False, note: str = "") -> HostPermission:
        self._validate_permission_target(device_path)
        permission = self.permissions.grant_safe_read(device_path, confirm=confirm, note=note)
        if self.snapshot is not None:
            self.snapshot.host_permission = permission
        logger.info("host access granted: safe_read device=%s", device_path)
        return permission

    def grant_workspace(
        self,
        device_path: str,
        *,
        confirm: bool = False,
        phrase: str | None = None,
        note: str = "",
    ) -> HostPermission:
        self._validate_permission_target(device_path)
        permission = self.permissions.grant_workspace(device_path, confirm=confirm, phrase=phrase, note=note)
        if self.snapshot is not None:
            self.snapshot.host_permission = permission
        logger.info("host access granted: workspace device=%s", device_path)
        return permission

    def revoke_host_access(self, *, confirm: bool = False) -> HostPermission:
        permission = self.permissions.revoke(confirm=confirm)
        if self.snapshot is not None:
            self.snapshot.host_permission = permission
        logger.info("host access revoked; USB Only Mode restored")
        return permission

    def create_workspace(
        self,
        partition_path: str,
        mountpoint: str | Path,
        *,
        confirm: bool = False,
        phrase: str | None = None,
    ) -> dict:
        permission = self.permissions.load()
        _, device, partition = self.resolve_partition(partition_path)
        safety = self.fs_checker.check(partition.path, partition.fstype)
        decision = self.permissions.decide_mount(partition, device, permission, safety)
        if permission.mode != HostAccessMode.WORKSPACE or not decision.allowed or decision.mode != "rw":
            raise PermissionDenied(
                "KACS Workspace creation requires explicit workspace permission for this device, "
                "a safe writable filesystem and a read-write approved mount."
            )
        if not partition.mounted or Path(partition.mountpoint) != Path(mountpoint):
            raise OperationFailed(
                f"{partition.path} must be mounted at {mountpoint} in approved workspace mode before creating directories."
            )
        if partition.mounted_ro:
            raise PermissionDenied("The partition is mounted read-only; workspace directories cannot be created.")
        allowed_token = partition.path if permission.allows(partition.path) else device.path
        created = create_workspace(
            Path(mountpoint),
            device_path=allowed_token,
            permission=permission,
            fs_safety=FilesystemSafety(decision.mode == "rw" and safety.safe_for_write, safety.state, safety.issues),
            confirm=confirm,
            phrase=phrase,
        )
        logger.info("workspace created at %s: created=%d existed=%d", created.root, len(created.created), len(created.existed))
        return created.to_dict()

    def validate_workspace_relative_path(self, mountpoint: str | Path, relative: str | Path) -> str:
        return str(validate_workspace_path(Path(mountpoint), relative))

    def apply_permission(self, permission: HostPermission) -> None:
        if self.snapshot is not None:
            self.snapshot.host_permission = permission


__all__ = ["StorageService", "ProbeError", "WORKSPACE_PHRASE"]
