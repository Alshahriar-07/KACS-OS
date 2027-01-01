"""Partition planning and independent safety validation.

All planning is pure (no system modification).  Executable plans are validated
again by :func:`validate_plan` immediately before destructive operations.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .errors import SafetyError, ValidationError
from .model import (
    ALIGNMENT,
    BIOS_GRUB_BYTES,
    BIOS_GRUB_GUID,
    DEFAULT_ESP_BYTES,
    DEFAULT_SWAP_BYTES,
    ESP_GUID,
    MIN_ESP_BYTES,
    MIN_HOME_BYTES,
    MIN_ROOT_BYTES,
    MIN_SWAP_BYTES,
    PARTITION_TABLE_RESERVE,
    DetectedOS,
    DiskInfo,
    DiskKind,
    FirmwareMode,
    InstallationMode,
    LiveSource,
    OSDetectionResult,
    PartitionAction,
    PartitionInfo,
    PartitionPlan,
    PartitionRole,
    PlannedPartition,
)

REUSABLE_LINUX_FSTYPES = frozenset({"ext2", "ext3", "ext4", "xfs", "btrfs"})
REUSABLE_ESP_FSTYPES = frozenset({"vfat", "fat", "fat32", "fat16", "msdos"})
CREATE_FILESYSTEMS = frozenset({"ext4", "vfat", "swap"})

MANUAL_ROLE_MAP = {
    "preserve": PartitionRole.DATA,
    "root": PartitionRole.ROOT,
    "home": PartitionRole.HOME,
    "swap": PartitionRole.SWAP,
    "esp": PartitionRole.ESP,
    "bios_grub": PartitionRole.BIOS_GRUB,
    "delete": PartitionRole.DATA,
}


def align_down(value: int, alignment: int = ALIGNMENT) -> int:
    return (value // alignment) * alignment


def align_up(value: int, alignment: int = ALIGNMENT) -> int:
    return ((value + alignment - 1) // alignment) * alignment


def _gib(value: int) -> str:
    return f"{value / (1024 ** 3):.2f} GiB"


@dataclass
class LayoutOptions:
    esp_bytes: int = DEFAULT_ESP_BYTES
    swap_bytes: int = DEFAULT_SWAP_BYTES
    separate_home: bool = False
    home_bytes: int | None = None
    min_root_bytes: int = MIN_ROOT_BYTES

    def validate(self) -> None:
        if self.esp_bytes < MIN_ESP_BYTES:
            raise ValidationError(f"EFI System Partition must be at least {_gib(MIN_ESP_BYTES)}")
        if self.swap_bytes < 0:
            raise ValidationError("Swap size cannot be negative")
        if self.swap_bytes not in (0,) and self.swap_bytes < MIN_SWAP_BYTES:
            raise ValidationError(f"Swap must be zero or at least {_gib(MIN_SWAP_BYTES)}")
        if self.home_bytes is not None and self.home_bytes < MIN_HOME_BYTES:
            raise ValidationError(f"Home partition must be at least {_gib(MIN_HOME_BYTES)}")
        if self.min_root_bytes < MIN_ROOT_BYTES:
            raise ValidationError(f"Root partition must be at least {_gib(MIN_ROOT_BYTES)}")


def free_ranges(disk: DiskInfo) -> list[tuple[int, int]]:
    """Return usable aligned unallocated byte ranges on the disk."""
    start_limit = ALIGNMENT
    end_limit = align_down(disk.size_bytes - PARTITION_TABLE_RESERVE)
    if end_limit <= start_limit:
        return []
    ranges: list[tuple[int, int]] = []
    cursor = start_limit
    for part in sorted(disk.partitions, key=lambda p: (p.start_bytes, p.end_bytes)):
        if part.size_bytes <= 0:
            continue
        p_start = max(part.start_bytes, 0)
        p_end = part.end_bytes
        if p_start > cursor:
            ranges.append((cursor, min(p_start, end_limit)))
        cursor = max(cursor, align_up(p_end))
    if cursor < end_limit:
        ranges.append((cursor, end_limit))
    return [(a, b) for a, b in ranges if b - a >= ALIGNMENT]


def _next_number(disk: DiskInfo) -> int:
    return (max((p.number for p in disk.partitions), default=0) + 1) or 1


def _entry(
    role: PartitionRole,
    action: PartitionAction,
    *,
    start: int,
    size: int,
    number: int,
    filesystem: str = "",
    mountpoint: str = "",
    label: str = "",
    path: str | None = None,
    existing_fstype: str = "",
    keep_data: bool = False,
) -> PlannedPartition:
    return PlannedPartition(
        role=role,
        action=action,
        path=path,
        number=number,
        start_bytes=start,
        size_bytes=size,
        filesystem=filesystem,
        mountpoint=mountpoint,
        label=label,
        keep_data=keep_data,
        existing_fstype=existing_fstype,
    )


def _fixed_prefix(
    start: int,
    *,
    number: int,
    firmware: FirmwareMode,
    partition_table: str,
    want_esp: bool,
    want_bios_grub: bool,
    esp_bytes: int,
) -> tuple[list[PlannedPartition], int]:
    entries: list[PlannedPartition] = []
    cursor = start
    num = number
    if firmware == FirmwareMode.BIOS and partition_table == "gpt" and want_bios_grub:
        entries.append(
            _entry(
                PartitionRole.BIOS_GRUB,
                PartitionAction.CREATE,
                start=cursor,
                size=BIOS_GRUB_BYTES,
                number=num,
                label="KACS_BIOS",
            )
        )
        cursor += BIOS_GRUB_BYTES
        num += 1
    if firmware == FirmwareMode.UEFI and want_esp:
        esp_size = align_up(esp_bytes)
        entries.append(
            _entry(
                PartitionRole.ESP,
                PartitionAction.CREATE,
                start=cursor,
                size=esp_size,
                number=num,
                filesystem="vfat",
                mountpoint="/boot/efi",
                label="KACS_ESP",
            )
        )
        cursor += esp_size
        num += 1
    return entries, cursor


def _layout_in_range(
    range_start: int,
    range_end: int,
    *,
    firmware: FirmwareMode,
    partition_table: str,
    base_number: int,
    options: LayoutOptions,
) -> tuple[list[PlannedPartition], list[str]]:
    """Create a layout filling [range_start, range_end) with ESP/bios_grub/root/home/swap."""
    notes: list[str] = []
    fixed, cursor = _fixed_prefix(
        range_start,
        number=base_number,
        firmware=firmware,
        partition_table=partition_table,
        want_esp=firmware == FirmwareMode.UEFI,
        want_bios_grub=True,
        esp_bytes=options.esp_bytes,
    )
    available = align_down(range_end - cursor)
    if available < options.min_root_bytes:
        raise ValidationError(
            f"Not enough space for KACS OS: need at least "
            f"{_gib(options.min_root_bytes + sum(e.size_bytes for e in fixed))} "
            f"available, found {_gib(available + sum(e.size_bytes for e in fixed))}"
        )

    home_bytes = 0
    want_home = options.separate_home or options.home_bytes is not None
    if want_home:
        if options.home_bytes is not None:
            desired_home = align_up(options.home_bytes)
        else:
            desired_home = max(MIN_HOME_BYTES, align_down(int(available * 0.25)))
        max_home = align_down(available - options.min_root_bytes)
        if max_home < MIN_HOME_BYTES:
            raise ValidationError(
                "Not enough space for a separate /home partition after reserving the root partition"
            )
        home_bytes = min(desired_home, max_home)
        if options.home_bytes is not None and home_bytes < desired_home:
            raise ValidationError(
                f"Requested /home size {_gib(desired_home)} does not fit; "
                f"maximum is {_gib(max_home)}"
            )

    remaining_after_home = available - home_bytes
    swap_bytes = 0
    if options.swap_bytes > 0:
        desired_swap = align_up(options.swap_bytes)
        swap_bytes = min(desired_swap, align_down(remaining_after_home - options.min_root_bytes))
        if swap_bytes < MIN_SWAP_BYTES:
            swap_bytes = 0
            notes.append("Swap was skipped: not enough space after reserving root and /home")
    root_bytes = remaining_after_home - swap_bytes
    if root_bytes < options.min_root_bytes:
        raise ValidationError("Not enough space for the root partition")

    entries = list(fixed)
    cursor = range_start + sum(e.size_bytes for e in entries)
    number = base_number + len(entries)
    entries.append(
        _entry(
            PartitionRole.ROOT,
            PartitionAction.CREATE,
            start=cursor,
            size=root_bytes,
            number=number,
            filesystem="ext4",
            mountpoint="/",
            label="KACS_ROOT",
        )
    )
    cursor += root_bytes
    number += 1
    if home_bytes > 0:
        entries.append(
            _entry(
                PartitionRole.HOME,
                PartitionAction.CREATE,
                start=cursor,
                size=home_bytes,
                number=number,
                filesystem="ext4",
                mountpoint="/home",
                label="KACS_HOME",
            )
        )
        cursor += home_bytes
        number += 1
    if swap_bytes > 0:
        entries.append(
            _entry(
                PartitionRole.SWAP,
                PartitionAction.CREATE,
                start=cursor,
                size=swap_bytes,
                number=number,
                filesystem="swap",
                mountpoint="swap",
                label="KACS_SWAP",
            )
        )
    return entries, notes


def _preserve_entries(disk: DiskInfo, exclude_paths: set[str]) -> list[PlannedPartition]:
    entries: list[PlannedPartition] = []
    for part in disk.partitions:
        if part.path in exclude_paths:
            continue
        entries.append(
            PlannedPartition(
                role=PartitionRole.DATA,
                action=PartitionAction.PRESERVE,
                path=part.path,
                number=part.number,
                start_bytes=part.start_bytes,
                size_bytes=part.size_bytes,
                filesystem=part.fstype,
                existing_fstype=part.fstype,
                keep_data=True,
                label=part.label,
                mountpoint="",
            )
        )
    return entries


def _os_list(os_result: OSDetectionResult | None) -> list[DetectedOS]:
    if os_result is None:
        return []
    return [o for o in os_result.oses if o.kind in ("windows", "linux")]


def plan_erase_disk(
    disk: DiskInfo,
    *,
    firmware: FirmwareMode,
    os_result: OSDetectionResult | None = None,
    mode: InstallationMode = InstallationMode.ERASE_DISK,
    options: LayoutOptions | None = None,
) -> PartitionPlan:
    if mode not in (InstallationMode.ERASE_DISK, InstallationMode.USB_INSTALL):
        raise ValidationError("plan_erase_disk only supports erase-disk or USB-install modes")
    if not disk.eligible:
        raise SafetyError(f"Disk {disk.path} is not eligible (live source, read-only or missing)")
    if mode == InstallationMode.USB_INSTALL and disk.kind != DiskKind.USB:
        raise SafetyError(
            f"USB install requires a separate USB target; {disk.path} is classified as {disk.kind.label}"
        )
    opts = options or LayoutOptions()
    opts.validate()
    if disk.size_bytes < ALIGNMENT + opts.esp_bytes + opts.min_root_bytes + PARTITION_TABLE_RESERVE:
        raise ValidationError(f"Disk {disk.path} is too small for KACS OS")
    entries, notes = _layout_in_range(
        ALIGNMENT,
        align_down(disk.size_bytes - PARTITION_TABLE_RESERVE),
        firmware=firmware,
        partition_table="gpt",
        base_number=1,
        options=opts,
    )
    existing = _os_list(os_result)
    actions = "ERASE AND INSTALL" if mode == InstallationMode.ERASE_DISK else "USB INSTALL"
    plan = PartitionPlan(
        disk_path=disk.path,
        mode=mode,
        firmware=firmware,
        partition_table="gpt",
        entries=entries,
        wipe_disk=True,
        esp_share_authorized=False,
        allow_os_overwrite=bool(existing) and mode == InstallationMode.ERASE_DISK,
        existing_os=existing,
        notes=[
            f"Mode: {actions} on {disk.path} ({disk.kind.label}, {_gib(disk.size_bytes)}).",
            "The entire disk partition table and all existing data will be erased.",
            *notes,
        ],
    )
    validate_plan(plan, disk, os_result=os_result)
    return plan


def _select_free_range(
    disk: DiskInfo, minimum_bytes: int, *, prefer_largest: bool = True
) -> tuple[int, int]:
    ranges = free_ranges(disk)
    candidates = [(a, b) for a, b in ranges if b - a >= minimum_bytes]
    if not candidates:
        largest = max((b - a for a, b in ranges), default=0)
        raise ValidationError(
            f"Not enough unallocated space on {disk.path}: need {_gib(minimum_bytes)}, "
            f"largest contiguous free region is {_gib(largest)}. "
            "No existing partition was resized or deleted."
        )
    if prefer_largest:
        return max(candidates, key=lambda r: (r[1] - r[0], -r[0]))
    return candidates[0]


def _required_prefix_bytes(
    *, firmware: FirmwareMode, partition_table: str, need_esp: bool, need_bios_grub: bool, esp_bytes: int
) -> int:
    total = 0
    if firmware == FirmwareMode.BIOS and partition_table == "gpt" and need_bios_grub:
        total += BIOS_GRUB_BYTES
    if firmware == FirmwareMode.UEFI and need_esp:
        total += align_up(esp_bytes)
    return total


def _plan_dual_boot_entries(
    disk: DiskInfo,
    *,
    firmware: FirmwareMode,
    partition_table: str,
    os_result: OSDetectionResult | None,
    options: LayoutOptions,
) -> tuple[list[PlannedPartition], list[str], bool]:
    notes: list[str] = []
    existing_esp = None
    if firmware == FirmwareMode.UEFI:
        esps = [p for p in disk.partitions if p.is_esp]
        if len(esps) > 1:
            raise ValidationError(
                f"Multiple EFI System Partitions detected on {disk.path}; use manual partitioning"
            )
        if esps:
            existing_esp = esps[0]
            if not existing_esp.fstype.lower() in REUSABLE_ESP_FSTYPES and existing_esp.fstype:
                raise ValidationError(
                    f"Existing ESP {existing_esp.path} is not FAT-compatible (detected {existing_esp.fstype})"
                )
    has_bios_grub = any(
        (p.parttype or "").lower() == BIOS_GRUB_GUID for p in disk.partitions
    )
    need_bios_grub = firmware == FirmwareMode.BIOS and partition_table == "gpt" and not has_bios_grub
    need_new_esp = firmware == FirmwareMode.UEFI and existing_esp is None
    prefix_bytes = _required_prefix_bytes(
        firmware=firmware,
        partition_table=partition_table,
        need_esp=need_new_esp,
        need_bios_grub=need_bios_grub,
        esp_bytes=options.esp_bytes,
    )
    minimum = prefix_bytes + options.min_root_bytes
    range_start, range_end = _select_free_range(disk, minimum)
    base_number = _next_number(disk)
    fixed, cursor = _fixed_prefix(
        range_start,
        number=base_number,
        firmware=firmware,
        partition_table=partition_table,
        want_esp=need_new_esp,
        want_bios_grub=need_bios_grub,
        esp_bytes=options.esp_bytes,
    )
    available = align_down(range_end - cursor)
    swap_bytes = 0
    if options.swap_bytes > 0:
        swap_bytes = min(
            align_up(options.swap_bytes), align_down(max(0, available - options.min_root_bytes))
        )
        if swap_bytes < MIN_SWAP_BYTES:
            swap_bytes = 0
            notes.append("Swap was skipped: no room after reserving the root partition")
    root_bytes = available - swap_bytes
    if root_bytes < options.min_root_bytes:
        raise ValidationError("Not enough free space for the KACS root partition")
    entries = list(fixed)
    cursor = range_start + sum(e.size_bytes for e in fixed)
    number = base_number + len(entries)
    entries.append(
        _entry(
            PartitionRole.ROOT,
            PartitionAction.CREATE,
            start=cursor,
            size=root_bytes,
            number=number,
            filesystem="ext4",
            mountpoint="/",
            label="KACS_ROOT",
        )
    )
    cursor += root_bytes
    number += 1
    if swap_bytes > 0:
        entries.append(
            _entry(
                PartitionRole.SWAP,
                PartitionAction.CREATE,
                start=cursor,
                size=swap_bytes,
                number=number,
                filesystem="swap",
                mountpoint="swap",
                label="KACS_SWAP",
            )
        )
    if existing_esp is not None:
        entries.insert(
            0,
            PlannedPartition(
                role=PartitionRole.ESP,
                action=PartitionAction.REUSE,
                path=existing_esp.path,
                number=existing_esp.number,
                start_bytes=existing_esp.start_bytes,
                size_bytes=existing_esp.size_bytes,
                filesystem="vfat",
                mountpoint="/boot/efi",
                label=existing_esp.label,
                existing_fstype=existing_esp.fstype,
                keep_data=True,
            ),
        )
        notes.append(
            f"Existing EFI System Partition {existing_esp.path} will be reused; its files are not formatted."
        )
    return entries, notes, existing_esp is not None


def plan_dual_boot(
    disk: DiskInfo,
    *,
    firmware: FirmwareMode,
    os_result: OSDetectionResult | None,
    options: LayoutOptions | None = None,
) -> PartitionPlan:
    if not disk.eligible:
        raise SafetyError(f"Disk {disk.path} is not eligible (live source, read-only or missing)")
    opts = options or LayoutOptions()
    opts.validate()
    existing_os = _os_list(os_result)
    if not existing_os:
        raise ValidationError(
            "No existing Windows or Linux installation was detected. "
            "Choose Erase Disk, Manual Partitioning, or install to a separate disk."
        )
    ptype = disk.ptype if disk.ptype in ("gpt", "msdos") else "gpt"
    if firmware == FirmwareMode.UEFI and ptype == "msdos":
        raise ValidationError(
            "The selected disk uses an MBR partition table while this system booted in UEFI mode. "
            "Automatic dual-boot will not convert the partition table; use manual partitioning on a GPT disk."
        )
    if disk.ptype not in ("gpt", "msdos") and disk.partitions:
        raise ValidationError(f"Unrecognised partition table on {disk.path}; refusing automatic dual-boot")

    entries, notes, shared_esp = _plan_dual_boot_entries(
        disk,
        firmware=firmware,
        partition_table=ptype,
        os_result=os_result,
        options=opts,
    )
    if firmware == FirmwareMode.BIOS and ptype == "msdos" and disk.partitions:
        first_start = min(p.start_bytes for p in disk.partitions if p.size_bytes > 0)
        if first_start < 1024 * 1024:
            raise ValidationError(
                "No post-MBR embedding gap before the first partition; "
                "GRUB BIOS cannot be installed safely without overwriting the MBR gap. "
                "Use a GPT disk with a BIOS Boot partition or manual partitioning."
            )
    touched = {e.path for e in entries if e.path}
    preserved = _preserve_entries(disk, touched)
    all_entries = preserved + entries
    all_entries.sort(key=lambda e: (e.start_bytes, e.number or 0))
    target_os = [o for o in existing_os if o.disk_path == disk.path]
    other_os = [o for o in existing_os if o.disk_path != disk.path]
    plan_notes = [
        "Dual-boot mode only writes to unallocated space; existing partitions are preserved.",
        *notes,
    ]
    if target_os:
        plan_notes.append(
            f"Existing OS partitions on {disk.path}: "
            + ", ".join(f"{o.name} ({o.partition_path})" for o in target_os)
        )
    if other_os:
        plan_notes.append(
            "Other detected operating systems: "
            + ", ".join(f"{o.name} ({o.partition_path})" for o in other_os)
        )
    if not target_os and disk.partitions:
        plan_notes.append(
            f"No operating system was detected on {disk.path}; KACS will be installed on this disk "
            "while existing data partitions on it are preserved."
        )
    plan = PartitionPlan(
        disk_path=disk.path,
        mode=InstallationMode.DUAL_BOOT,
        firmware=firmware,
        partition_table=ptype,
        entries=all_entries,
        wipe_disk=False,
        esp_share_authorized=shared_esp,
        allow_os_overwrite=False,
        existing_os=existing_os,
        notes=plan_notes,
    )
    validate_plan(plan, disk, os_result=os_result)
    return plan


@dataclass
class ManualAssignment:
    path: str
    role: str  # preserve | root | home | swap | esp | bios_grub | delete
    format: bool = False


def _validate_reuse(role: PartitionRole, part: PartitionInfo) -> None:
    fstype = part.fstype.lower()
    if role in (PartitionRole.ROOT, PartitionRole.HOME):
        if fstype not in REUSABLE_LINUX_FSTYPES:
            raise ValidationError(
                f"Partition {part.path} ({fstype or 'unknown filesystem'}) cannot be reused as "
                f"{role.value} without formatting"
            )
    elif role == PartitionRole.SWAP:
        if fstype != "swap":
            raise ValidationError(f"Partition {part.path} is not a swap partition")
    elif role == PartitionRole.ESP:
        if fstype not in REUSABLE_ESP_FSTYPES and fstype:
            raise ValidationError(
                f"Partition {part.path} ({fstype}) is not FAT-compatible and cannot be reused as ESP"
            )
    elif role == PartitionRole.BIOS_GRUB:
        if (part.parttype or "").lower() != BIOS_GRUB_GUID and part.size_bytes > 2 * 1024 * 1024:
            raise ValidationError(
                f"Partition {part.path} is not a BIOS Boot Partition (must be unformatted, about 1 MiB)"
            )


def build_manual_plan(
    disk: DiskInfo,
    *,
    firmware: FirmwareMode,
    os_result: OSDetectionResult | None,
    assignments: list[ManualAssignment],
    auto_free_space: bool = False,
    allow_os_overwrite: bool = False,
    options: LayoutOptions | None = None,
) -> PartitionPlan:
    """Build a manual partition plan.

    Existing partitions default to PRESERVE.  Only partitions explicitly assigned
    a role are reused, formatted or deleted.  ``auto_free_space`` allocates any
    missing mandatory partitions in unallocated space without touching existing
    partitions.
    """
    if not disk.eligible:
        raise SafetyError(f"Disk {disk.path} is not eligible (live source, read-only or missing)")
    opts = options or LayoutOptions()
    opts.validate()
    if not disk.ptype and disk.partitions:
        raise ValidationError(f"Unrecognised partition table on {disk.path}")

    parts_by_path = {p.path: p for p in disk.partitions}
    assigned: dict[str, ManualAssignment] = {}
    for item in assignments:
        if item.role not in MANUAL_ROLE_MAP:
            raise ValidationError(f"Unknown manual partition role: {item.role!r}")
        if item.path not in parts_by_path:
            raise ValidationError(f"Partition {item.path} does not exist on {disk.path}")
        if item.path in assigned:
            raise ValidationError(f"Partition {item.path} was assigned more than once")
        assigned[item.path] = item

    os_paths = {o.partition_path for o in _os_list(os_result) if o.partition_path}
    efi_populated: set[str] = set()
    if os_result:
        efi_populated = {o.partition_path for o in os_result.oses if o.kind == "efi" and o.partition_path}
    esp_paths = {p.path for p in disk.partitions if p.is_esp}

    # In UEFI manual mode, reuse an existing ESP by default when the user did
    # not assign any ESP partition (explicit preserve/delete/format choices are
    # never overridden).  This keeps other bootloaders on a shared ESP intact.
    if firmware == FirmwareMode.UEFI and not any(
        item.role == "esp" for item in assigned.values()
    ) and not any(path in assigned for path in esp_paths):
        for part in sorted(disk.partitions, key=lambda p: (p.start_bytes, p.number)):
            if part.is_esp:
                assigned[part.path] = ManualAssignment(path=part.path, role="esp", format=False)
                break

    entries: list[PlannedPartition] = []
    active_roles: dict[PartitionRole, list[str]] = {}
    protected_touched: list[str] = []
    reuse_esp = False
    for part in sorted(disk.partitions, key=lambda p: (p.start_bytes, p.number)):
        item = assigned.get(part.path)
        if item is None or item.role == "preserve":
            entries.append(
                PlannedPartition(
                    role=PartitionRole.DATA,
                    action=PartitionAction.PRESERVE,
                    path=part.path,
                    number=part.number,
                    start_bytes=part.start_bytes,
                    size_bytes=part.size_bytes,
                    filesystem=part.fstype,
                    existing_fstype=part.fstype,
                    keep_data=True,
                    label=part.label,
                )
            )
            continue
        if item.role == "delete":
            if part.path in os_paths or part.path in efi_populated:
                protected_touched.append(part.path)
            entries.append(
                PlannedPartition(
                    role=PartitionRole.DATA,
                    action=PartitionAction.DELETE,
                    path=part.path,
                    number=part.number,
                    start_bytes=part.start_bytes,
                    size_bytes=part.size_bytes,
                    filesystem=part.fstype,
                    existing_fstype=part.fstype,
                    keep_data=False,
                    label=part.label,
                )
            )
            continue
        role = MANUAL_ROLE_MAP[item.role]
        if role == PartitionRole.ESP and firmware != FirmwareMode.UEFI:
            raise ValidationError(
                "An EFI System Partition role was selected, but the system booted in BIOS mode"
            )
        if role == PartitionRole.BIOS_GRUB and (firmware != FirmwareMode.BIOS or disk.ptype == "msdos"):
            raise ValidationError(
                "A BIOS Boot Partition is only valid for BIOS boot on a GPT disk"
            )
        action = PartitionAction.FORMAT if item.format else PartitionAction.REUSE
        filesystem = part.fstype
        mountpoint = {
            PartitionRole.ROOT: "/",
            PartitionRole.HOME: "/home",
            PartitionRole.SWAP: "swap",
            PartitionRole.ESP: "/boot/efi",
            PartitionRole.BIOS_GRUB: "",
            PartitionRole.DATA: "",
        }[role]
        label = part.label
        if action == PartitionAction.FORMAT:
            if role in (PartitionRole.ROOT, PartitionRole.HOME):
                filesystem = "ext4"
            elif role == PartitionRole.SWAP:
                filesystem = "swap"
            elif role == PartitionRole.ESP:
                filesystem = "vfat"
                if part.path in esp_paths and (efi_populated or os_paths):
                    protected_touched.append(part.path)
            elif role == PartitionRole.BIOS_GRUB:
                filesystem = ""
            if not label:
                label = {
                    PartitionRole.ROOT: "KACS_ROOT",
                    PartitionRole.HOME: "KACS_HOME",
                    PartitionRole.SWAP: "KACS_SWAP",
                    PartitionRole.ESP: "KACS_ESP",
                    PartitionRole.BIOS_GRUB: "KACS_BIOS",
                }.get(role, "")
            if part.path in os_paths:
                protected_touched.append(part.path)
        else:
            _validate_reuse(role, part)
            if role == PartitionRole.ESP:
                reuse_esp = True
        entries.append(
            PlannedPartition(
                role=role,
                action=action,
                path=part.path,
                number=part.number,
                start_bytes=part.start_bytes,
                size_bytes=part.size_bytes,
                filesystem=filesystem,
                mountpoint=mountpoint,
                label=label if action == PartitionAction.FORMAT else part.label,
                existing_fstype=part.fstype,
                keep_data=action == PartitionAction.REUSE,
            )
        )
        active_roles.setdefault(role, []).append(part.path)

    deleted_paths = {e.path for e in entries if e.action == PartitionAction.DELETE}
    for role in (PartitionRole.ROOT, PartitionRole.HOME, PartitionRole.SWAP, PartitionRole.ESP):
        if len(active_roles.get(role, [])) > 1:
            raise ValidationError(
                f"More than one partition was assigned role '{role.value}': "
                + ", ".join(active_roles[role])
            )
        if role == PartitionRole.ROOT and not active_roles.get(role) and not auto_free_space:
            raise ValidationError("Manual partitioning requires exactly one root (/) partition")
        if role == PartitionRole.ESP and firmware == FirmwareMode.UEFI:
            if not active_roles.get(role) and not auto_free_space:
                raise ValidationError(
                    "UEFI installation requires an EFI System Partition (select an existing ESP or "
                    "enable automatic use of unallocated space)"
                )

    if firmware == FirmwareMode.UEFI and disk.ptype == "msdos" and disk.partitions:
        raise ValidationError(
            "UEFI mode requires a GPT disk with an EFI System Partition; this disk uses MBR. "
            "Automatic conversion of an existing MBR disk is not performed."
        )

    need_root = not active_roles.get(PartitionRole.ROOT)
    need_esp = (
        firmware == FirmwareMode.UEFI and not active_roles.get(PartitionRole.ESP)
    )
    if firmware == FirmwareMode.UEFI and not disk.partitions:
        table = "gpt"
    else:
        table = disk.ptype if disk.ptype in ("gpt", "msdos") else "gpt"
    has_bios_grub = bool(active_roles.get(PartitionRole.BIOS_GRUB)) or any(
        (p.parttype or "").lower() == BIOS_GRUB_GUID for p in disk.partitions
    )
    need_bios_grub = firmware == FirmwareMode.BIOS and table == "gpt" and not has_bios_grub
    need_swap = not active_roles.get(PartitionRole.SWAP)
    notes: list[str] = []
    new_entries: list[PlannedPartition] = []
    if auto_free_space:
        prefix_bytes = _required_prefix_bytes(
            firmware=firmware,
            partition_table=table,
            need_esp=need_esp,
            need_bios_grub=need_bios_grub,
            esp_bytes=opts.esp_bytes,
        )
        minimum = prefix_bytes + (opts.min_root_bytes if need_root else 0)
        if not need_root and need_swap:
            minimum = prefix_bytes + min(opts.swap_bytes, MIN_SWAP_BYTES)
        range_start, range_end = _select_free_range(disk, minimum)
        base_number = _next_number(disk)
        fixed, cursor = _fixed_prefix(
            range_start,
            number=base_number,
            firmware=firmware,
            partition_table=table,
            want_esp=need_esp,
            want_bios_grub=need_bios_grub,
            esp_bytes=opts.esp_bytes,
        )
        available = align_down(range_end - cursor)
        if need_root:
            swap_bytes = 0
            if need_swap and opts.swap_bytes > 0:
                swap_bytes = min(
                    align_up(opts.swap_bytes), align_down(max(0, available - opts.min_root_bytes))
                )
                if swap_bytes < MIN_SWAP_BYTES:
                    swap_bytes = 0
                    notes.append("Swap was skipped: not enough unallocated space after root")
            root_bytes = available - swap_bytes
            if root_bytes < opts.min_root_bytes:
                raise ValidationError(
                    "Not enough unallocated space for a new root partition of at least "
                    f"{_gib(opts.min_root_bytes)}"
                )
            number = base_number + len(fixed)
            new_entries.extend(fixed)
            new_entries.append(
                _entry(
                    PartitionRole.ROOT,
                    PartitionAction.CREATE,
                    start=cursor,
                    size=root_bytes,
                    number=number,
                    filesystem="ext4",
                    mountpoint="/",
                    label="KACS_ROOT",
                )
            )
            cursor += root_bytes
            number += 1
            if swap_bytes > 0:
                new_entries.append(
                    _entry(
                        PartitionRole.SWAP,
                        PartitionAction.CREATE,
                        start=cursor,
                        size=swap_bytes,
                        number=number,
                        filesystem="swap",
                        mountpoint="swap",
                        label="KACS_SWAP",
                    )
                )
        else:
            number = base_number + len(fixed)
            new_entries.extend(fixed)
            cursor = range_start + sum(e.size_bytes for e in fixed)
            if need_swap and opts.swap_bytes > 0:
                swap_bytes = min(align_up(opts.swap_bytes), available)
                if swap_bytes >= MIN_SWAP_BYTES:
                    new_entries.append(
                        _entry(
                            PartitionRole.SWAP,
                            PartitionAction.CREATE,
                            start=cursor,
                            size=swap_bytes,
                            number=number,
                            filesystem="swap",
                            mountpoint="swap",
                            label="KACS_SWAP",
                        )
                    )
                else:
                    notes.append("Swap was skipped: not enough unallocated space")
        if not new_entries and not need_root and not need_esp and not need_bios_grub and not need_swap:
            notes.append("No additional partitions were required in unallocated space")
        elif new_entries:
            notes.append(
                "New partition(s) will be created in unallocated space: "
                + ", ".join(f"{e.role.value} ({_gib(e.size_bytes)})" for e in new_entries)
            )
    elif need_esp:
        raise ValidationError("UEFI installation requires an EFI System Partition")

    all_entries = list(entries) + list(new_entries)
    all_entries.sort(key=lambda e: (e.start_bytes, e.number or 0))
    if protected_touched and not allow_os_overwrite:
        raise SafetyError(
            "The manual plan would format or delete an existing operating system or populated EFI "
            "System Partition: "
            + ", ".join(sorted(set(protected_touched)))
            + ". Enable explicit existing-OS overwrite confirmation to proceed."
        )
    plan_notes = [
        "Manual partitioning: only partitions explicitly assigned an action are modified.",
        *notes,
    ]
    if allow_os_overwrite and protected_touched:
        plan_notes.append(
            "Explicit confirmation to overwrite existing OS/boot partitions: "
            + ", ".join(sorted(set(protected_touched)))
        )
    plan = PartitionPlan(
        disk_path=disk.path,
        mode=InstallationMode.MANUAL,
        firmware=firmware,
        partition_table=table,
        entries=all_entries,
        wipe_disk=False,
        esp_share_authorized=reuse_esp,
        allow_os_overwrite=bool(allow_os_overwrite and protected_touched),
        existing_os=_os_list(os_result),
        notes=plan_notes,
    )
    validate_plan(plan, disk, os_result=os_result)
    return plan


def _protected_paths(plan: PartitionPlan, os_result: OSDetectionResult | None) -> set[str]:
    protected = {
        o.partition_path
        for o in plan.existing_os
        if o.kind in ("windows", "linux") and o.partition_path
    }
    if os_result is not None:
        protected.update(
            o.partition_path
            for o in os_result.oses
            if o.kind in ("windows", "linux") and o.partition_path
        )
        protected.update(o.partition_path for o in os_result.oses if o.kind == "efi" and o.partition_path)
    return protected


def _overlaps(a_start: int, a_end: int, b_start: int, b_end: int) -> bool:
    return a_start < b_end and b_start < a_end


def validate_plan(
    plan: PartitionPlan,
    disk: DiskInfo,
    *,
    os_result: OSDetectionResult | None = None,
    live_source: LiveSource | None = None,
) -> None:
    """Independently validate a partition plan before any destructive action."""
    if disk.path != plan.disk_path:
        raise SafetyError(
            f"Plan target {plan.disk_path} does not match selected disk {disk.path}; refusing"
        )
    if not disk.exists or disk.readonly:
        raise SafetyError(f"Target disk {disk.path} is missing or read-only")
    if disk.is_live_source or (live_source and live_source.disk_path == disk.path):
        raise SafetyError(
            f"Refusing to modify {disk.path}: it contains the currently running live medium"
        )
    if plan.mode == InstallationMode.USB_INSTALL and disk.kind != DiskKind.USB:
        raise SafetyError(
            f"USB install target {disk.path} is not a USB device (detected {disk.kind.label})"
        )

    if plan.wipe_disk:
        if plan.mode not in (InstallationMode.ERASE_DISK, InstallationMode.USB_INSTALL):
            raise SafetyError("An erase-disk plan is only valid in Erase Disk or Install to USB mode")
        destructive = [e for e in plan.entries if e.action != PartitionAction.CREATE]
        if destructive:
            raise SafetyError("Erase-disk plans may only contain CREATE partition entries")
        if any(e.role in (PartitionRole.DATA,) for e in plan.entries):
            raise SafetyError("Erase-disk plans cannot contain data/preserve partitions")
    else:
        if plan.mode in (InstallationMode.ERASE_DISK, InstallationMode.USB_INSTALL):
            raise SafetyError("Erase Disk and Install to USB modes require a full-disk wipe plan")
    if plan.mode == InstallationMode.DUAL_BOOT:
        if any(e.action in (PartitionAction.FORMAT, PartitionAction.DELETE) for e in plan.entries):
            raise SafetyError("Dual-boot mode must never format or delete an existing partition")
        if any(e.action == PartitionAction.CREATE and disk.ptype not in ("gpt", "msdos") and disk.partitions for e in plan.entries):
            raise SafetyError("Cannot create partitions on a disk with an unrecognised partition table")

    protected = _protected_paths(plan, os_result)
    parts = {p.path: p for p in disk.partitions}
    active = [e for e in plan.entries if e.action not in (PartitionAction.DELETE, PartitionAction.PRESERVE)]
    role_counts: dict[PartitionRole, int] = {}
    for entry in active:
        if entry.role != PartitionRole.DATA:
            role_counts[entry.role] = role_counts.get(entry.role, 0) + 1
    if role_counts.get(PartitionRole.ROOT, 0) != 1:
        raise SafetyError("Plan must contain exactly one active root (/) partition")
    if role_counts.get(PartitionRole.ESP, 0) > 1:
        raise SafetyError("Plan contains more than one EFI System Partition")
    if role_counts.get(PartitionRole.HOME, 0) > 1:
        raise SafetyError("Plan contains more than one /home partition")
    if role_counts.get(PartitionRole.SWAP, 0) > 1:
        raise SafetyError("Plan contains more than one swap partition")
    if plan.firmware == FirmwareMode.UEFI and role_counts.get(PartitionRole.ESP, 0) != 1:
        raise SafetyError("UEFI plans require exactly one EFI System Partition")
    if plan.firmware == FirmwareMode.BIOS and role_counts.get(PartitionRole.ESP, 0) > 0:
        raise SafetyError("BIOS plans must not assign an EFI System Partition role")

    deleted_paths = {e.path for e in plan.entries if e.action == PartitionAction.DELETE and e.path}
    creates: list[PlannedPartition] = []
    for entry in plan.entries:
        if entry.action == PartitionAction.CREATE:
            if entry.role == PartitionRole.ESP and entry.size_bytes < MIN_ESP_BYTES:
                raise SafetyError(
                    f"New EFI System Partition is too small ({_gib(entry.size_bytes)}); "
                    f"minimum is {_gib(MIN_ESP_BYTES)}"
                )
            if entry.role == PartitionRole.ROOT and entry.size_bytes < MIN_ROOT_BYTES:
                raise SafetyError(
                    f"Root partition is too small ({_gib(entry.size_bytes)}); minimum is {_gib(MIN_ROOT_BYTES)}"
                )
            if entry.start_bytes <= 0 or entry.start_bytes % ALIGNMENT != 0:
                raise SafetyError(
                    f"New {entry.role.value} partition start {entry.start_bytes} is not 1 MiB aligned"
                )
            if entry.size_bytes <= 0 or entry.size_bytes % ALIGNMENT != 0:
                raise SafetyError(
                    f"New {entry.role.value} partition size {entry.size_bytes} is not 1 MiB aligned"
                )
            if entry.start_bytes < ALIGNMENT:
                raise SafetyError("New partition overlaps the partition table area")
            if entry.end_bytes > disk.size_bytes - PARTITION_TABLE_RESERVE:
                raise SafetyError(
                    f"New {entry.role.value} partition extends beyond the end of {disk.path}"
                )
            if not (entry.role == PartitionRole.BIOS_GRUB and entry.filesystem == "") and entry.filesystem not in CREATE_FILESYSTEMS:
                raise SafetyError(
                    f"Unsupported filesystem for new partition: {entry.filesystem!r} "
                    f"(supported: {', '.join(sorted(CREATE_FILESYSTEMS))})"
                )
            if not plan.wipe_disk:
                for part in disk.partitions:
                    if part.path in deleted_paths:
                        continue
                    if _overlaps(entry.start_bytes, entry.end_bytes, part.start_bytes, part.end_bytes):
                        raise SafetyError(
                            f"New {entry.role.value} partition overlaps existing partition "
                            f"{part.path}; refusing"
                        )
            creates.append(entry)
        elif entry.action in (PartitionAction.FORMAT, PartitionAction.DELETE, PartitionAction.REUSE, PartitionAction.PRESERVE):
            if not entry.path or entry.path not in parts:
                raise SafetyError(
                    f"Plan references partition {entry.path!r} which does not exist on {disk.path}"
                )
            part = parts[entry.path]
            if part.is_live:
                raise SafetyError(f"Refusing to modify live partition {entry.path}")
            if entry.action == PartitionAction.PRESERVE:
                continue
            if entry.action == PartitionAction.REUSE:
                _validate_reuse(entry.role, part)
            if entry.action in (PartitionAction.FORMAT, PartitionAction.DELETE):
                if entry.path in protected and not plan.allow_os_overwrite:
                    raise SafetyError(
                        f"Refusing to {entry.action.value} {entry.path}: an existing OS or boot "
                        "partition would be destroyed without explicit overwrite confirmation"
                    )
                if part.is_mounted:
                    raise SafetyError(
                        f"Refusing to {entry.action.value} mounted partition {entry.path} "
                        f"({', '.join(part.mountpoints)})"
                    )
            if entry.action == PartitionAction.FORMAT and entry.role == PartitionRole.ESP:
                if not plan.allow_os_overwrite and os_result is not None:
                    if any(e.kind == "efi" and e.partition_path == entry.path for e in os_result.oses):
                        raise SafetyError(
                            f"Refusing to format populated EFI System Partition {entry.path} "
                            "without explicit overwrite confirmation"
                        )
        else:
            raise SafetyError(f"Unknown partition action: {entry.action}")
    for i, first in enumerate(creates):
        for second in creates[i + 1 :]:
            if _overlaps(first.start_bytes, first.end_bytes, second.start_bytes, second.end_bytes):
                raise SafetyError("Two new partitions overlap in the plan")
                return


def active_plan_summary(plan: PartitionPlan) -> dict:
    return {
        "disk": plan.disk_path,
        "mode": plan.mode.value,
        "wipe_disk": plan.wipe_disk,
        "protected_partitions": sorted(
            {o.partition_path for o in plan.existing_os if o.partition_path}
        ),
        "entries": [e.to_dict() for e in plan.entries],
    }
