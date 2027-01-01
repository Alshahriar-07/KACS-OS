"""Data model for KACS OS installer plans and configuration."""

from __future__ import annotations

import hashlib
import json
import secrets as _secrets
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from .errors import SafetyError, ValidationError

KIB = 1024
MIB = 1024 * KIB
GIB = 1024 * MIB

# GPT partition type GUIDs.
ESP_GUID = "c12a7328-f81f-11d2-ba4b-00a0c93ec93b"
BIOS_GRUB_GUID = "21686148-6449-6e6f-744e-656564454649"
LINUX_FS_GUID = "0fc63daf-8483-4772-8e79-3d69d8477de4"
LINUX_SWAP_GUID = "0657fd6d-a4ab-43c4-84e5-0933c84b4f4f"
MICROSOFT_BASIC_DATA_GUID = "ebd0a0a2-b9e5-4433-87c0-68b6b72699c7"

ALIGNMENT = 2048 * 512  # 1 MiB in bytes
PARTITION_TABLE_RESERVE = 1 * MIB
MIN_ROOT_BYTES = 8 * GIB
MIN_ESP_BYTES = 256 * MIB
DEFAULT_ESP_BYTES = 512 * MIB
MIN_SWAP_BYTES = 256 * MIB
DEFAULT_SWAP_BYTES = 2 * GIB
MIN_HOME_BYTES = 1 * GIB
BIOS_GRUB_BYTES = 1 * MIB


class FirmwareMode(str, Enum):
    UEFI = "uefi"
    BIOS = "bios"


class InstallationMode(str, Enum):
    ERASE_DISK = "erase_disk"
    USB_INSTALL = "usb_install"
    MANUAL = "manual"
    DUAL_BOOT = "dual_boot"


class PartitionRole(str, Enum):
    ESP = "esp"
    ROOT = "root"
    HOME = "home"
    SWAP = "swap"
    BIOS_GRUB = "bios_grub"
    DATA = "data"


class PartitionAction(str, Enum):
    CREATE = "create"
    FORMAT = "format"
    REUSE = "reuse"
    DELETE = "delete"
    PRESERVE = "preserve"


class DiskKind(str, Enum):
    HDD = "hdd"
    SATA_SSD = "sata_ssd"
    NVME = "nvme"
    USB = "usb"
    VIRTUAL = "virtual"
    OTHER = "other"

    @property
    def label(self) -> str:
        return {
            DiskKind.HDD: "HDD",
            DiskKind.SATA_SSD: "SATA SSD",
            DiskKind.NVME: "NVMe SSD",
            DiskKind.USB: "USB storage",
            DiskKind.VIRTUAL: "Virtual disk",
            DiskKind.OTHER: "Disk",
        }[self]


@dataclass
class PartitionInfo:
    path: str
    name: str
    number: int
    start_bytes: int
    size_bytes: int
    fstype: str = ""
    label: str = ""
    uuid: str = ""
    parttype: str = ""
    partlabel: str = ""
    mountpoints: list[str] = field(default_factory=list)
    disk_path: str = ""
    pkname: str = ""
    is_esp: bool = False
    is_live: bool = False
    readonly: bool = False

    @property
    def end_bytes(self) -> int:
        return self.start_bytes + self.size_bytes

    @property
    def is_mounted(self) -> bool:
        return any(mp for mp in self.mountpoints if mp)

    def to_public_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "name": self.name,
            "number": self.number,
            "start_bytes": self.start_bytes,
            "size_bytes": self.size_bytes,
            "fstype": self.fstype,
            "label": self.label,
            "uuid": self.uuid,
            "parttype": self.parttype,
            "partlabel": self.partlabel,
            "mountpoints": list(self.mountpoints),
            "disk_path": self.disk_path,
            "is_esp": self.is_esp,
            "is_live": self.is_live,
            "readonly": self.readonly,
        }


@dataclass
class DiskInfo:
    path: str
    name: str
    size_bytes: int
    model: str = ""
    serial: str = ""
    tran: str = ""
    rotational: bool = False
    removable: bool = False
    readonly: bool = False
    ptype: str = ""
    partitions: list[PartitionInfo] = field(default_factory=list)
    is_live_source: bool = False
    live_reasons: list[str] = field(default_factory=list)
    kind: DiskKind = DiskKind.OTHER
    exists: bool = True

    @property
    def eligible(self) -> bool:
        return self.exists and not self.readonly and not self.is_live_source

    def partition_by_path(self, path: str) -> PartitionInfo | None:
        for part in self.partitions:
            if part.path == path:
                return part
        return None

    def to_public_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "name": self.name,
            "size_bytes": self.size_bytes,
            "model": self.model,
            "serial": self.serial,
            "tran": self.tran,
            "rotational": self.rotational,
            "removable": self.removable,
            "readonly": self.readonly,
            "ptype": self.ptype,
            "kind": self.kind.value,
            "kind_label": self.kind.label,
            "eligible": self.eligible,
            "is_live_source": self.is_live_source,
            "live_reasons": list(self.live_reasons),
            "partitions": [p.to_public_dict() for p in self.partitions],
        }


@dataclass
class LiveSource:
    disk_path: str | None = None
    partition_path: str | None = None
    medium_mount: str | None = None
    device: str | None = None
    reasons: list[str] = field(default_factory=list)

    def to_public_dict(self) -> dict[str, Any]:
        return {
            "disk_path": self.disk_path,
            "partition_path": self.partition_path,
            "medium_mount": self.medium_mount,
            "device": self.device,
            "reasons": list(self.reasons),
        }


@dataclass
class DetectedOS:
    kind: str  # "windows", "linux", "efi", "swap", "data"
    name: str
    version: str = ""
    disk_path: str = ""
    partition_path: str = ""
    evidence: str = ""

    def to_public_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "name": self.name,
            "version": self.version,
            "disk_path": self.disk_path,
            "partition_path": self.partition_path,
            "evidence": self.evidence,
        }


@dataclass
class OSDetectionResult:
    oses: list[DetectedOS] = field(default_factory=list)
    esp_partitions: list[PartitionInfo] = field(default_factory=list)

    def esp_on_disk(self, disk_path: str) -> list[PartitionInfo]:
        return [p for p in self.esp_partitions if p.disk_path == disk_path]

    def oses_on_disk(self, disk_path: str) -> list[DetectedOS]:
        return [o for o in self.oses if o.disk_path == disk_path and o.kind in ("windows", "linux")]

    def protected_partition_paths(self) -> set[str]:
        return {o.partition_path for o in self.oses if o.kind in ("windows", "linux") and o.partition_path}

    def to_public_dict(self) -> dict[str, Any]:
        return {
            "oses": [o.to_public_dict() for o in self.oses],
            "esp_partitions": [p.to_public_dict() for p in self.esp_partitions],
        }


@dataclass
class PlannedPartition:
    role: PartitionRole
    action: PartitionAction
    path: str | None = None
    number: int | None = None
    start_bytes: int = 0
    size_bytes: int = 0
    filesystem: str = ""
    mountpoint: str = ""
    label: str = ""
    keep_data: bool = False
    existing_fstype: str = ""

    @property
    def end_bytes(self) -> int:
        return self.start_bytes + self.size_bytes

    def to_dict(self) -> dict[str, Any]:
        return {
            "role": self.role.value,
            "action": self.action.value,
            "path": self.path,
            "number": self.number,
            "start_bytes": self.start_bytes,
            "size_bytes": self.size_bytes,
            "filesystem": self.filesystem,
            "mountpoint": self.mountpoint,
            "label": self.label,
            "keep_data": self.keep_data,
            "existing_fstype": self.existing_fstype,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PlannedPartition":
        return cls(
            role=PartitionRole(data["role"]),
            action=PartitionAction(data["action"]),
            path=data.get("path"),
            number=data.get("number"),
            start_bytes=int(data.get("start_bytes", 0)),
            size_bytes=int(data.get("size_bytes", 0)),
            filesystem=data.get("filesystem", ""),
            mountpoint=data.get("mountpoint", ""),
            label=data.get("label", ""),
            keep_data=bool(data.get("keep_data", False)),
            existing_fstype=data.get("existing_fstype", ""),
        )


@dataclass
class PartitionPlan:
    disk_path: str
    mode: InstallationMode
    firmware: FirmwareMode
    partition_table: str = "gpt"  # "gpt" or "msdos"
    entries: list[PlannedPartition] = field(default_factory=list)
    wipe_disk: bool = False
    esp_share_authorized: bool = False
    allow_os_overwrite: bool = False
    existing_os: list[DetectedOS] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def entries_for(self, action: PartitionAction | None = None) -> list[PlannedPartition]:
        if action is None:
            return list(self.entries)
        return [e for e in self.entries if e.action == action]

    def role_entries(self, role: PartitionRole) -> list[PlannedPartition]:
        return [e for e in self.entries if e.role == role and e.action != PartitionAction.DELETE]

    def to_dict(self) -> dict[str, Any]:
        return {
            "disk_path": self.disk_path,
            "mode": self.mode.value,
            "firmware": self.firmware.value,
            "partition_table": self.partition_table,
            "wipe_disk": self.wipe_disk,
            "esp_share_authorized": self.esp_share_authorized,
            "allow_os_overwrite": self.allow_os_overwrite,
            "existing_os": [o.to_public_dict() for o in self.existing_os],
            "notes": list(self.notes),
            "entries": [e.to_dict() for e in self.entries],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PartitionPlan":
        return cls(
            disk_path=data["disk_path"],
            mode=InstallationMode(data["mode"]),
            firmware=FirmwareMode(data["firmware"]),
            partition_table=data.get("partition_table", "gpt"),
            wipe_disk=bool(data.get("wipe_disk", False)),
            esp_share_authorized=bool(data.get("esp_share_authorized", False)),
            allow_os_overwrite=bool(data.get("allow_os_overwrite", False)),
            existing_os=[
                DetectedOS(
                    kind=o.get("kind", ""),
                    name=o.get("name", ""),
                    version=o.get("version", ""),
                    disk_path=o.get("disk_path", ""),
                    partition_path=o.get("partition_path", ""),
                    evidence=o.get("evidence", ""),
                )
                for o in data.get("existing_os", [])
                if isinstance(o, dict)
            ],
            notes=list(data.get("notes", [])),
            entries=[PlannedPartition.from_dict(e) for e in data.get("entries", [])],
        )


@dataclass
class InstallConfig:
    mode: InstallationMode
    disk_path: str
    plan: PartitionPlan
    firmware: FirmwareMode
    locale: str = "en_US.UTF-8"
    language_name: str = "English (United States)"
    keyboard_layout: str = "us"
    keyboard_variant: str = ""
    timezone: str = "UTC"
    username: str = ""
    full_name: str = ""
    hostname: str = "kacs"
    password: str = field(default="", repr=False)
    persist_network: bool = True
    version: str = "1.0"

    def public_dict(self) -> dict[str, Any]:
        """Serializable configuration without the user password."""
        return {
            "version": self.version,
            "mode": self.mode.value,
            "disk_path": self.disk_path,
            "firmware": self.firmware.value,
            "locale": self.locale,
            "language_name": self.language_name,
            "keyboard_layout": self.keyboard_layout,
            "keyboard_variant": self.keyboard_variant,
            "timezone": self.timezone,
            "username": self.username,
            "full_name": self.full_name,
            "hostname": self.hostname,
            "persist_network": self.persist_network,
            "plan": self.plan.to_dict(),
        }

    def to_json(self, include_password: bool = False) -> str:
        data = self.public_dict()
        if include_password:
            data["password"] = self.password
        return json.dumps(data, indent=2, sort_keys=True)

    @classmethod
    def from_dict(cls, data: dict[str, Any], password: str = "") -> "InstallConfig":
        mode = InstallationMode(data["mode"])
        plan = PartitionPlan.from_dict(data["plan"])
        return cls(
            mode=mode,
            disk_path=data["disk_path"],
            plan=plan,
            firmware=FirmwareMode(data["firmware"]),
            locale=data.get("locale", "en_US.UTF-8"),
            language_name=data.get("language_name", "English (United States)"),
            keyboard_layout=data.get("keyboard_layout", "us"),
            keyboard_variant=data.get("keyboard_variant", ""),
            timezone=data.get("timezone", "UTC"),
            username=data.get("username", ""),
            full_name=data.get("full_name", ""),
            hostname=data.get("hostname", "kacs"),
            password=password,
            persist_network=bool(data.get("persist_network", True)),
            version=data.get("version", "1.0"),
        )


@dataclass
class Authorization:
    plan_digest: str
    phrase: str
    confirmed: bool = True


def canonical_config_json(config: InstallConfig) -> str:
    return json.dumps(config.public_dict(), sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def compute_plan_digest(config: InstallConfig) -> str:
    return hashlib.sha256(canonical_config_json(config).encode("utf-8")).hexdigest()


def compute_partition_plan_digest(plan: PartitionPlan) -> str:
    """Digest binding an execution permit to an exact partition plan."""
    return hashlib.sha256(
        json.dumps(plan.to_dict(), sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    ).hexdigest()


@dataclass(frozen=True)
class ExecutionPermit:
    """One-shot proof that an engine verified authorization for a specific plan."""

    authorization_digest: str
    plan_digest: str
    disk_path: str
    firmware: str = ""


def expected_confirmation_phrase(config: InstallConfig) -> str:
    digest = compute_plan_digest(config)
    disk_token = config.disk_path.rsplit("/", 1)[-1] or config.disk_path
    verb = {
        InstallationMode.ERASE_DISK: "ERASE",
        InstallationMode.USB_INSTALL: "INSTALL USB",
        InstallationMode.MANUAL: "APPLY PLAN",
        InstallationMode.DUAL_BOOT: "DUAL BOOT",
    }[config.mode]
    return f"{verb} {disk_token} {digest[:4]}"


def authorize(config: InstallConfig, typed_phrase: str) -> Authorization:
    expected = expected_confirmation_phrase(config)
    cleaned = (typed_phrase or "").strip()
    if not _secrets.compare_digest(cleaned, expected):
        raise ValidationError(f"Confirmation phrase does not match. Expected: {expected}")
    return Authorization(plan_digest=compute_plan_digest(config), phrase=cleaned)


def verify_authorization(config: InstallConfig, authorization: Authorization | None) -> None:
    if authorization is None or not authorization.confirmed:
        raise SafetyError("Explicit user authorization is required before any destructive operation")
    digest = compute_plan_digest(config)
    expected = expected_confirmation_phrase(config)
    if not _secrets.compare_digest(authorization.plan_digest, digest):
        raise SafetyError("Authorization does not match the current installation plan (plan changed after confirmation)")
    if not _secrets.compare_digest(authorization.phrase, expected):
        raise SafetyError("Authorization phrase does not match the current installation plan")
    if not authorization.confirmed:
        raise SafetyError("Authorization was not confirmed")


@dataclass
class ResolvedPartition:
    role: PartitionRole
    action: PartitionAction
    path: str
    size_bytes: int = 0
    start_bytes: int = 0
    number: int | None = None
    filesystem: str = ""
    mountpoint: str = ""
    label: str = ""
    uuid: str = ""
    parttype: str = ""
    keep_data: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "role": self.role.value,
            "action": self.action.value,
            "path": self.path,
            "size_bytes": self.size_bytes,
            "start_bytes": self.start_bytes,
            "number": self.number,
            "filesystem": self.filesystem,
            "mountpoint": self.mountpoint,
            "label": self.label,
            "uuid": self.uuid,
            "parttype": self.parttype,
            "keep_data": self.keep_data,
        }


@dataclass
class ProgressEvent:
    stage: str
    message: str
    overall_percent: float
    stage_percent: float = 0.0
    status: str = "update"  # start | update | done | error | cancelled
    cancellable: bool = False


@dataclass
class VerificationCheck:
    name: str
    ok: bool
    detail: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "ok": self.ok, "detail": self.detail}


@dataclass
class VerificationReport:
    checks: list[VerificationCheck] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return bool(self.checks) and all(c.ok for c in self.checks)

    @property
    def failures(self) -> list[VerificationCheck]:
        return [c for c in self.checks if not c.ok]

    def to_dict(self) -> dict[str, Any]:
        return {"ok": self.ok, "checks": [c.to_dict() for c in self.checks]}


@dataclass
class InstallResult:
    success: bool
    cancelled: bool = False
    error: str = ""
    verification: VerificationReport | None = None
    log_path: str = ""
    resolved_partitions: list[ResolvedPartition] = field(default_factory=list)
    duration_s: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "cancelled": self.cancelled,
            "error": self.error,
            "verification": self.verification.to_dict() if self.verification else None,
            "log_path": self.log_path,
            "resolved_partitions": [p.to_dict() for p in self.resolved_partitions],
            "duration_s": self.duration_s,
        }


def detect_firmware(efi_path: str | None = None) -> FirmwareMode:
    from pathlib import Path

    path = Path(efi_path) if efi_path is not None else Path("/sys/firmware/efi")
    return FirmwareMode.UEFI if path.exists() else FirmwareMode.BIOS
