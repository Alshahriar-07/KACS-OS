"""STEP 04 installer-ready storage discovery.

Provides read-only target discovery and safety metadata. It never formats,
resizes, partitions, or modifies bootloaders. The running live USB is always
marked ineligible as an installation target.
"""

from __future__ import annotations

from pathlib import Path

from .models import DeviceKind, InstallTarget, StorageDevice, StorageSnapshot

LINUX_INSTALL_FSTYPES = {"ext4", "xfs", "btrfs"}


def default_uefi_boot() -> bool:
    return Path("/sys/firmware/efi").exists()


def discover_install_targets(snapshot: StorageSnapshot, *, uefi_boot: bool | None = None) -> list[InstallTarget]:
    if uefi_boot is None:
        uefi_boot = default_uefi_boot()
    bootloader_mode = "uefi" if uefi_boot else "bios"
    targets: list[InstallTarget] = []
    for device in snapshot.devices:
        is_running_live = device.path == snapshot.running_medium_path or any(p.is_running_medium for p in device.partitions)
        is_running_os = (
            snapshot.mode.value == "installed"
            and any(p.path == snapshot.root_mount for p in device.partitions)
        )
        is_usb = device.transport == "usb" or device.removable or device.hotplug or any(p.is_usb for p in device.partitions)
        evidence: list[str] = []
        for part in device.partitions:
            evidence.extend(f"{part.path}: {e}" for e in part.os_evidence)
            if part.contains_os and not part.os_evidence:
                evidence.append(f"{part.path}: existing OS evidence")
        existing_os = bool(evidence) or device.kind == DeviceKind.INSTALLED_OS_DISK
        has_reusable = any(
            (p.fstype or "").lower() in LINUX_INSTALL_FSTYPES and not p.contains_os and not p.is_running_medium
            for p in device.partitions
        )
        requires_reformat = not has_reusable
        block_reasons: list[str] = []
        if is_running_live:
            block_reasons.append("Running live USB/medium cannot be an installation target.")
        if is_running_os:
            block_reasons.append("Hosts the currently running installed OS; refusing as an installation target.")
        if device.size_bytes <= 0:
            block_reasons.append("Device capacity is unknown.")
        eligible = not block_reasons
        target = InstallTarget(
            disk_path=device.path,
            disk_name=device.name,
            size_bytes=device.size_bytes,
            model=device.model,
            transport=device.transport,
            is_running_live_usb=is_running_live,
            is_running_system_disk=is_running_os,
            is_external=bool(is_usb),
            is_host_storage=device.kind in {DeviceKind.HOST_STORAGE, DeviceKind.INSTALLED_OS_DISK},
            existing_os_detected=existing_os,
            existing_os_evidence=evidence,
            partitions=[
                {
                    "path": p.path,
                    "size_bytes": p.size_bytes,
                    "fstype": p.fstype,
                    "label": p.label,
                    "mountpoint": p.mountpoint,
                    "mounted": p.mounted,
                    "contains_os": p.contains_os,
                    "is_running_medium": p.is_running_medium,
                }
                for p in device.partitions
            ],
            eligible_for_installer=eligible,
            requires_existing_os_confirmation=existing_os,
            requires_reformat=requires_reformat,
            requires_manual_partitioning=True,
            bootloader_mode=bootloader_mode,
            block_reasons=block_reasons,
            integration_notes=[
                "STEP 04 installer must require explicit target confirmation and show a partition preview.",
                "STEP 04 must not silently format/resize or modify bootloaders; preserve existing OS/data.",
                "STEP 03 performs read-only discovery only; no installation capability is implemented.",
            ],
        )
        targets.append(target)
    return targets


def summarize_targets(targets: list[InstallTarget]) -> dict:
    return {
        "count": len(targets),
        "eligible": [t.disk_path for t in targets if t.eligible_for_installer],
        "protected_live_media": [t.disk_path for t in targets if t.is_running_live_usb],
        "existing_os_disks": [t.disk_path for t in targets if t.existing_os_detected],
    }
