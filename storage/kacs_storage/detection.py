"""Storage device detection and classification.

Runs lsblk on Linux, parses the JSON defensively, and classifies devices into:
live USB (temporary/persistent), installed OS disk, host/internal storage,
external storage, and other. Read-only probes only; no writes or mounts occur.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Callable

from .models import (
    DeviceKind,
    HostPermission,
    Partition,
    PersistenceInfo,
    StorageDevice,
    StorageMode,
    StorageSnapshot,
)
from .persistence import detect_persistence
from .runner import CommandResult, CommandRunner, SubprocessRunner
from .safety import ProbeError

LSBLK_FIELDS = (
    "NAME", "PATH", "TYPE", "SIZE", "FSTYPE", "LABEL", "UUID", "PARTLABEL",
    "MOUNTPOINTS", "RO", "RM", "HOTPLUG", "MODEL", "TRAN", "SERIAL", "PKNAME",
)


def _as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    return str(value).strip().lower() in {"1", "true", "yes"}


def _as_int(value: Any) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _mountpoints(entry: dict[str, Any]) -> list[str]:
    raw = entry.get("mountpoints")
    if raw is None:
        raw = entry.get("mountpoint")
    if isinstance(raw, str):
        return [raw] if raw else []
    if isinstance(raw, list):
        return [m for m in raw if isinstance(m, str) and m]
    return []


def _parse_mounts(text: str) -> list[tuple[str, str, str]]:
    rows: list[tuple[str, str, str]] = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) >= 3:
            rows.append((parts[0], parts[1].replace("\\040", " "), parts[2]))
    return rows


def default_read_text(path: str) -> str:
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def default_free_space(path: str) -> int | None:
    try:
        st = os.statvfs(path)
        return int(st.f_bavail * st.f_frsize)
    except OSError:
        return None


class StorageDetector:
    def __init__(
        self,
        runner: CommandRunner | None = None,
        *,
        read_text: Callable[[str], str] = default_read_text,
        free_space: Callable[[str], int | None] = default_free_space,
        conf_reader: Callable[[str], str | None] | None = None,
        live_medium_path: str = "/run/live/medium",
    ):
        self.runner = runner or SubprocessRunner()
        self.read_text = read_text
        self.free_space = free_space
        self.conf_reader = conf_reader
        self.live_medium_path = live_medium_path.rstrip("/") or "/"

    def probe_lsblk(self) -> dict[str, Any]:
        result: CommandResult = self.runner.run(
            ["lsblk", "-J", "-b", "-o", ",".join(LSBLK_FIELDS)], timeout=15.0
        )
        if result.returncode != 0:
            detail = (result.stderr or result.stdout).strip() or f"exit code {result.returncode}"
            if result.returncode == 127:
                raise ProbeError(
                    "lsblk is unavailable on this host; storage detection requires a Linux system (use tests with a fake runner or run inside KACS OS).",
                    details={"command": "lsblk", "error": detail},
                )
            raise ProbeError(f"lsblk failed: {detail}", details={"command": "lsblk", "returncode": result.returncode})
        try:
            data = json.loads(result.stdout or "{}")
        except json.JSONDecodeError as exc:
            raise ProbeError(f"Could not parse lsblk JSON: {exc}") from exc
        if not isinstance(data, dict):
            raise ProbeError("Unexpected lsblk output structure.")
        return data

    def detect(self, host_permission: HostPermission | None = None) -> StorageSnapshot:
        cmdline = self.read_text("/proc/cmdline").strip()
        tokens = cmdline.split()
        live_boot = any(t == "boot=live" or t.startswith("boot=live") for t in tokens)
        persistence_requested = "persistence" in tokens
        mounts = _parse_mounts(self.read_text("/proc/mounts"))
        root_source = ""
        root_fstype = ""
        for source, mountpoint, fstype in mounts:
            if mountpoint == "/":
                root_source, root_fstype = source, fstype
                break

        data = self.probe_lsblk()
        blockdevices = data.get("blockdevices", [])
        if not isinstance(blockdevices, list):
            raise ProbeError("lsblk JSON has no blockdevices list.")

        warnings: list[str] = []
        devices: list[StorageDevice] = []
        all_partitions: list[Partition] = []
        running_path = ""
        running_disk_path = ""

        def build_partition(entry: dict[str, Any], parent: dict[str, Any], disk_path: str) -> Partition:
            name = str(entry.get("name", ""))
            path = str(entry.get("path") or f"/dev/{name}")
            mps = _mountpoints(entry)
            mountpoint = mps[0] if mps else ""
            tran = str(parent.get("tran") or "").lower()
            removable = _as_bool(parent.get("rm")) or _as_bool(parent.get("hotplug"))
            part = Partition(
                name=name,
                path=path,
                parent=str(parent.get("path") or disk_path or ""),
                size_bytes=_as_int(entry.get("size")),
                fstype=str(entry.get("fstype") or ""),
                label=str(entry.get("label") or ""),
                partlabel=str(entry.get("partlabel") or ""),
                uuid=str(entry.get("uuid") or ""),
                mountpoint=mountpoint,
                mounted_ro=_as_bool(entry.get("ro")) or True,
                transport=tran,
                model=str(parent.get("model") or "").strip(),
                serial=str(parent.get("serial") or "").strip(),
                removable=removable,
                hotplug=_as_bool(parent.get("hotplug")),
                is_usb=(tran == "usb") or _as_bool(parent.get("rm")) or _as_bool(parent.get("hotplug")),
            )
            if mps:
                part.mounted_ro = _as_bool(entry.get("ro")) if "ro" in entry else False
                if mountpoint == "/" and root_fstype and root_fstype != "overlay":
                    part.contains_os = True
                    part.os_evidence.append("root filesystem mounted at /")
                if mountpoint in {"/boot", "/boot/efi", "/usr", "/var"} and root_fstype != "overlay":
                    part.contains_os = True
                    part.os_evidence.append(f"system mount at {mountpoint}")
                if mountpoint == self.live_medium_path or mountpoint.startswith(self.live_medium_path + "/"):
                    part.is_running_medium = True
                part.free_bytes = self.free_space(mountpoint)
            label_l = part.label.lower()
            partlabel_l = part.partlabel.lower()
            if part.fstype.lower() == "vfat" and not part.contains_os and "efi" in partlabel_l:
                part.os_evidence.append("EFI system partition detected")
            if part.fstype.lower() in {"ext4", "xfs", "btrfs"} and any(
                hint in label_l for hint in ("kali", "kacs", "linux")
            ):
                part.contains_os = True
                part.os_evidence.append(f"filesystem label '{part.label}' suggests an installed Linux OS")
            if label_l == "persistence" or partlabel_l == "persistence":
                part.is_persistence = True
            if part.fstype.lower() in {"crypto_luks", "crypto_luks2"} or partlabel_l == "crypto_luks":
                part.encrypted = True
            return part

        for disk in blockdevices:
            if not isinstance(disk, dict):
                continue
            dtype = str(disk.get("type") or "").lower()
            if dtype not in {"disk", "rom"}:
                # Skip loop devices unless explicitly mounted as the live medium.
                if not any(mp.startswith(self.live_medium_path) for mp in _mountpoints(disk)):
                    continue
            name = str(disk.get("name", ""))
            path = str(disk.get("path") or f"/dev/{name}")
            device = StorageDevice(
                name=name,
                path=path,
                size_bytes=_as_int(disk.get("size")),
                model=str(disk.get("model") or "").strip(),
                serial=str(disk.get("serial") or "").strip(),
                transport=str(disk.get("tran") or "").lower(),
                removable=_as_bool(disk.get("rm")),
                hotplug=_as_bool(disk.get("hotplug")),
                readonly=_as_bool(disk.get("ro")),
            )
            children = disk.get("children") or []
            if children:
                for child in children:
                    if not isinstance(child, dict):
                        continue
                    ctype = str(child.get("type") or "").lower()
                    if ctype in {"disk", "rom"}:
                        continue
                    part = build_partition(child, disk, path)
                    device.partitions.append(part)
                    all_partitions.append(part)
            else:
                # Whole-device filesystem (e.g. live ISO CD-ROM, superfloppy USB).
                part = build_partition(disk, disk, path)
                if dtype == "rom" or part.mountpoint or part.fstype or part.label:
                    device.partitions.append(part)
                    all_partitions.append(part)
            devices.append(device)

        # Identify the running live medium (mountpoint or matching ISO label).
        live_candidates: list[tuple[StorageDevice, Partition]] = []
        for device in devices:
            for part in device.partitions:
                if part.mountpoint == self.live_medium_path or part.mountpoint.startswith(self.live_medium_path + "/"):
                    live_candidates.append((device, part))
        if not live_candidates and live_boot:
            for device in devices:
                for part in device.partitions:
                    if (part.label or "").upper() == "KACS_OS" or (part.path and part.path in root_source):
                        live_candidates.append((device, part))
                        break
        if live_candidates:
            live_device, live_part = live_candidates[0]
            live_part.is_running_medium = True
            running_path = live_part.path
            running_disk_path = live_device.path
            live_device.warnings.append("Hosts the running live medium; protected from install/unmount operations.")
        elif live_boot or root_fstype == "overlay":
            warnings.append("Live boot detected but the running live medium could not be identified from mounts.")

        persistence: PersistenceInfo = detect_persistence(
            all_partitions,
            requested=persistence_requested,
            conf_reader=self.conf_reader,
        )

        # Classify device roles and partition flags.
        for device in devices:
            device_is_usb = (
                device.transport == "usb"
                or device.removable
                or device.hotplug
                or any(p.is_usb for p in device.partitions)
            )
            has_running = device.path == running_disk_path or any(p.is_running_medium for p in device.partitions)
            has_os = any(p.contains_os or p.os_evidence for p in device.partitions)
            has_persistence = any(p.is_persistence for p in device.partitions)
            if has_running:
                device.kind = (
                    DeviceKind.PERSISTENT_USB if device_is_usb and has_persistence
                    else DeviceKind.LIVE_USB if device_is_usb
                    else DeviceKind.LIVE_MEDIUM
                )
            elif has_os:
                device.kind = DeviceKind.INSTALLED_OS_DISK
            elif device_is_usb:
                device.kind = DeviceKind.EXTERNAL_STORAGE
            elif str(device.transport) in {"sata", "nvme", "ata", "scsi", "mmc", "vmbus"} or not device_is_usb:
                device.kind = DeviceKind.HOST_STORAGE
            else:
                device.kind = DeviceKind.OTHER

            for part in device.partitions:
                part.is_host_storage = device.kind in {DeviceKind.HOST_STORAGE, DeviceKind.INSTALLED_OS_DISK}
                part.is_external = device.kind in {DeviceKind.EXTERNAL_STORAGE, DeviceKind.LIVE_USB, DeviceKind.PERSISTENT_USB, DeviceKind.LIVE_MEDIUM}
                if part.is_running_medium:
                    part.is_host_storage = False

        # If a host/internal partition holds the running installed OS, its disk is installed OS.
        if not live_boot and root_fstype and root_fstype != "overlay" and root_source.startswith("/dev/"):
            for device in devices:
                for part in device.partitions:
                    if part.path == root_source:
                        part.contains_os = True
                        part.os_evidence.append("root filesystem mounted at /")
                        device.kind = DeviceKind.INSTALLED_OS_DISK
                        part.is_host_storage = True

        if persistence.status.value == "encrypted_locked" and persistence_requested:
            warnings.append("Encrypted persistence is requested but locked; temporary live mode is used unless it is unlocked.")
        if persistence.requested and not persistence.active:
            warnings.append("Persistence requested but unavailable; temporary live mode is active.")
        if persistence.status.value == "invalid":
            warnings.append("Persistence partition was found but is invalid; temporary live mode is active.")
        if live_boot and not persistence.requested:
            persistence.message = (
                "Live temporary mode: session changes are discarded on reboot. " + persistence.message
            )

        if live_boot or root_fstype == "overlay" or running_path:
            mode = StorageMode.LIVE_PERSISTENT if (persistence.requested and persistence.active) else StorageMode.LIVE_TEMPORARY
        elif root_fstype and root_fstype != "overlay" and root_source:
            mode = StorageMode.INSTALLED
        else:
            mode = StorageMode.UNKNOWN

        return StorageSnapshot(
            mode=mode,
            devices=devices,
            persistence=persistence,
            host_permission=host_permission or HostPermission(),
            running_medium_path=running_path,
            root_mount=root_source,
            root_fstype=root_fstype,
            boot_cmdline=cmdline,
            warnings=warnings,
        )
