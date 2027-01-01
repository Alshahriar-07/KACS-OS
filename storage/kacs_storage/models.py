"""Data models for the KACS OS STEP 03 storage subsystem.

Pure Python standard-library models shared by detection, policy, operations,
the terminal interface and future Step 04 installer integration.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class StorageMode(str, Enum):
    LIVE_TEMPORARY = "live_temporary"
    LIVE_PERSISTENT = "live_persistent"
    INSTALLED = "installed"
    UNKNOWN = "unknown"


class DeviceKind(str, Enum):
    LIVE_USB = "live_usb"
    PERSISTENT_USB = "persistent_usb"
    LIVE_MEDIUM = "live_medium"
    INSTALLED_OS_DISK = "installed_os_disk"
    HOST_STORAGE = "host_storage"
    EXTERNAL_STORAGE = "external_storage"
    OTHER = "other"


class PersistenceStatus(str, Enum):
    NOT_CONFIGURED = "not_configured"
    AVAILABLE = "available"
    ENCRYPTED_LOCKED = "encrypted_locked"
    INVALID = "invalid"
    UNSUPPORTED = "unsupported"


class HostAccessMode(str, Enum):
    USB_ONLY = "usb_only"
    SAFE_READ = "safe_read"
    WORKSPACE = "workspace"


@dataclass
class Partition:
    name: str
    path: str
    parent: str = ""
    size_bytes: int = 0
    fstype: str = ""
    label: str = ""
    partlabel: str = ""
    uuid: str = ""
    mountpoint: str = ""
    mounted_ro: bool = True
    is_running_medium: bool = False
    is_persistence: bool = False
    encrypted: bool = False
    contains_os: bool = False
    os_evidence: list[str] = field(default_factory=list)
    free_bytes: int | None = None
    transport: str = ""
    model: str = ""
    serial: str = ""
    removable: bool = False
    hotplug: bool = False
    is_host_storage: bool = False
    is_external: bool = False
    is_usb: bool = False

    @property
    def mounted(self) -> bool:
        return bool(self.mountpoint)

    @property
    def mount_state(self) -> str:
        if not self.mounted:
            return "unmounted"
        return "mounted (read-only)" if self.mounted_ro else "mounted (read-write)"

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["mounted"] = self.mounted
        data["mount_state"] = self.mount_state
        return data


@dataclass
class StorageDevice:
    name: str
    path: str
    size_bytes: int = 0
    model: str = ""
    serial: str = ""
    transport: str = ""
    removable: bool = False
    hotplug: bool = False
    readonly: bool = False
    kind: DeviceKind = DeviceKind.OTHER
    partitions: list[Partition] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def free_bytes(self) -> int | None:
        values = [p.free_bytes for p in self.partitions if p.free_bytes is not None]
        return sum(values) if values else None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["kind"] = self.kind.value
        data["partitions"] = [p.to_dict() for p in self.partitions]
        data["free_bytes"] = self.free_bytes
        return data


@dataclass
class PersistenceInfo:
    status: PersistenceStatus = PersistenceStatus.NOT_CONFIGURED
    partition_path: str = ""
    encrypted: bool = False
    unlock_required: bool = False
    paths: list[str] = field(default_factory=list)
    label: str = ""
    message: str = ""
    requested: bool = False
    active: bool = False

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["status"] = self.status.value
        return data


@dataclass
class HostPermission:
    mode: HostAccessMode = HostAccessMode.USB_ONLY
    device_paths: list[str] = field(default_factory=list)
    approved_at: str = ""
    note: str = ""

    @property
    def host_access_granted(self) -> bool:
        return self.mode in (HostAccessMode.SAFE_READ, HostAccessMode.WORKSPACE)

    @property
    def host_write_allowed(self) -> bool:
        return self.mode == HostAccessMode.WORKSPACE

    def allows(self, device_path: str) -> bool:
        return device_path in self.device_paths

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["mode"] = self.mode.value
        data["host_access_granted"] = self.host_access_granted
        data["host_write_allowed"] = self.host_write_allowed
        return data


@dataclass
class StorageSnapshot:
    mode: StorageMode = StorageMode.UNKNOWN
    devices: list[StorageDevice] = field(default_factory=list)
    persistence: PersistenceInfo = field(default_factory=PersistenceInfo)
    host_permission: HostPermission = field(default_factory=HostPermission)
    running_medium_path: str = ""
    root_mount: str = ""
    root_fstype: str = ""
    boot_cmdline: str = ""
    warnings: list[str] = field(default_factory=list)
    probed_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    )

    def all_partitions(self) -> list[Partition]:
        return [p for d in self.devices for p in d.partitions]

    def find_partition(self, path: str) -> Partition | None:
        for p in self.all_partitions():
            if p.path == path:
                return p
        return None

    def find_device_for_path(self, path: str) -> StorageDevice | None:
        for d in self.devices:
            if d.path == path or any(p.path == path for p in d.partitions):
                return d
        return None

    def to_dict(self) -> dict[str, Any]:
        return {
            "mode": self.mode.value,
            "devices": [d.to_dict() for d in self.devices],
            "persistence": self.persistence.to_dict(),
            "host_permission": self.host_permission.to_dict(),
            "running_medium_path": self.running_medium_path,
            "root_mount": self.root_mount,
            "root_fstype": self.root_fstype,
            "boot_cmdline": self.boot_cmdline,
            "warnings": self.warnings,
            "probed_at": self.probed_at,
        }


@dataclass
class FilesystemSafety:
    safe_for_write: bool = True
    state: str = "safe"
    issues: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class MountDecision:
    allowed: bool = False
    mode: str = ""
    options: list[str] = field(default_factory=list)
    reason: str = ""
    requires_confirmation: bool = True
    requires_workspace: bool = False

    @property
    def read_only(self) -> bool:
        return self.mode == "ro"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class StorageHealth:
    device: str
    status: str = "unknown"
    summary: str = ""
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class InstallTarget:
    disk_path: str
    disk_name: str
    size_bytes: int = 0
    model: str = ""
    transport: str = ""
    is_running_live_usb: bool = False
    is_running_system_disk: bool = False
    is_external: bool = False
    is_host_storage: bool = False
    existing_os_detected: bool = False
    existing_os_evidence: list[str] = field(default_factory=list)
    partitions: list[dict[str, Any]] = field(default_factory=list)
    eligible_for_installer: bool = False
    requires_existing_os_confirmation: bool = False
    requires_reformat: bool = False
    requires_manual_partitioning: bool = True
    bootloader_mode: str = "unknown"
    block_reasons: list[str] = field(default_factory=list)
    integration_notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class LayoutValidation:
    valid: bool = False
    total_bytes: int = 0
    required_bytes: int = 0
    os_bytes: int = 0
    persistence_bytes: int = 0
    reserve_bytes: int = 0
    reasons: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
