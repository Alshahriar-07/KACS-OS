"""Shared helpers for KACS OS installer tests (standard library only)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INSTALLER_ROOT = ROOT / "installer"
if str(INSTALLER_ROOT) not in sys.path:
    sys.path.insert(0, str(INSTALLER_ROOT))

from kacs_installer.model import (  # noqa: E402
    ALIGNMENT,
    ESP_GUID,
    GIB,
    MIB,
    DetectedOS,
    DiskInfo,
    DiskKind,
    FirmwareMode,
    OSDetectionResult,
    PartitionInfo,
)

KIB = 1024


def make_disk(
    *,
    path: str = "/dev/sda",
    name: str = "sda",
    size_bytes: int = 20 * GIB,
    kind: DiskKind = DiskKind.VIRTUAL,
    ptype: str = "gpt",
    partitions: list[PartitionInfo] | None = None,
    tran: str = "",
    rotational: bool = False,
    live: bool = False,
) -> DiskInfo:
    return DiskInfo(
        path=path,
        name=name,
        size_bytes=size_bytes,
        model="Test Disk",
        tran=tran,
        rotational=rotational,
        ptype=ptype,
        partitions=list(partitions or []),
        is_live_source=live,
        kind=kind,
    )


def make_part(
    number: int,
    start_bytes: int,
    size_bytes: int,
    *,
    disk_path: str = "/dev/sda",
    disk_name: str = "sda",
    fstype: str = "ext4",
    label: str = "",
    is_esp: bool = False,
    parttype: str = "",
    uuid: str = "",
    mountpoints: list[str] | None = None,
    live: bool = False,
) -> PartitionInfo:
    sep = "p" if disk_name and (disk_name[-1].isdigit() or disk_name.startswith(("nvme", "loop"))) else ""
    part_name = f"{disk_name}{sep}{number}" if disk_name else f"part{number}"
    return PartitionInfo(
        path=f"{disk_path}{sep}{number}" if disk_path.endswith(disk_name) else f"{disk_path}p{number}",
        name=part_name,
        number=number,
        start_bytes=start_bytes,
        size_bytes=size_bytes,
        fstype=fstype,
        label=label,
        uuid=uuid,
        parttype=parttype or (ESP_GUID if is_esp else ""),
        mountpoints=list(mountpoints or []),
        disk_path=disk_path,
        pkname=disk_name,
        is_esp=is_esp,
        is_live=live,
    )


def os_result(*oses: DetectedOS, esps: list[PartitionInfo] | None = None) -> OSDetectionResult:
    return OSDetectionResult(oses=list(oses), esp_partitions=list(esps or []))


def windows_os(partition_path: str, disk_path: str = "/dev/sda") -> DetectedOS:
    return DetectedOS(
        kind="windows",
        name="Windows",
        version="",
        disk_path=disk_path,
        partition_path=partition_path,
        evidence="test fixture",
    )


def linux_os(partition_path: str, disk_path: str = "/dev/sda", name: str = "Kali GNU/Linux") -> DetectedOS:
    return DetectedOS(
        kind="linux",
        name=name,
        version="2026.4",
        disk_path=disk_path,
        partition_path=partition_path,
        evidence="test fixture",
    )
