"""Pure-Python wizard state and planning helpers (no GTK dependency).

Keeping this module free of GTK imports makes the installer's mode/disk/plan
logic testable on any Python 3 host while the GTK wizard remains a thin view.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..discovery import DiscoveryResult
from ..errors import InstallerError, SafetyError, ValidationError
from ..model import (
    DetectedOS,
    DiskInfo,
    DiskKind,
    FirmwareMode,
    InstallConfig,
    InstallationMode,
    PartitionPlan,
)
from ..planning import (
    LayoutOptions,
    ManualAssignment,
    build_manual_plan,
    free_ranges,
    plan_dual_boot,
    plan_erase_disk,
)
from ..validation import LANGUAGES, KEYBOARD_LAYOUTS, COMMON_TIMEZONES

MODE_LABELS: dict[InstallationMode, str] = {
    InstallationMode.ERASE_DISK: "Erase Disk and Install KACS OS",
    InstallationMode.MANUAL: "Manual Partitioning",
    InstallationMode.DUAL_BOOT: "Install Alongside an Existing OS (Dual Boot)",
    InstallationMode.USB_INSTALL: "Install KACS OS to a USB Storage Device",
}

MODE_DESCRIPTIONS: dict[InstallationMode, str] = {
    InstallationMode.ERASE_DISK: (
        "Erases the entire selected internal disk and installs KACS OS on it. "
        "All data, partitions and operating systems on that disk will be destroyed."
    ),
    InstallationMode.MANUAL: (
        "Choose exactly which partitions are preserved, reused, formatted or deleted. "
        "Only partitions you explicitly assign are modified."
    ),
    InstallationMode.DUAL_BOOT: (
        "Keeps existing operating systems and creates KACS OS in unallocated free space. "
        "Existing partitions are never formatted, resized or deleted."
    ),
    InstallationMode.USB_INSTALL: (
        "Installs a bootable KACS OS onto a separate USB storage device. "
        "The USB device running this live session is blocked and can never be selected."
    ),
}

MANUAL_ROLES: list[tuple[str, str]] = [
    ("preserve", "Preserve (leave untouched)"),
    ("root", "Use as root (/)"),
    ("home", "Use as /home"),
    ("swap", "Use as swap"),
    ("esp", "Use as EFI System Partition (/boot/efi)"),
    ("bios_grub", "Use as BIOS Boot Partition"),
    ("delete", "Delete partition"),
]


@dataclass
class WizardState:
    discovery: DiscoveryResult | None = None
    mode: InstallationMode = InstallationMode.ERASE_DISK
    disk_path: str | None = None
    plan: PartitionPlan | None = None
    plan_error: str = ""
    layout: LayoutOptions = field(default_factory=LayoutOptions)
    auto_free_space: bool = True
    allow_os_overwrite: bool = False
    # partition path -> (role, format)
    manual: dict[str, tuple[str, bool]] = field(default_factory=dict)
    language_code: str = "en_US"
    language_name: str = "English (United States)"
    locale: str = "en_US.UTF-8"
    keyboard_layout: str = "us"
    keyboard_variant: str = ""
    timezone: str = "UTC"
    username: str = ""
    full_name: str = ""
    hostname: str = "kacs"
    password: str = ""
    persist_network: bool = True
    version: str = "2026.4-step04"

    # ------------------------------------------------------------------ data
    @property
    def firmware(self) -> FirmwareMode:
        return self.discovery.firmware if self.discovery else FirmwareMode.UEFI

    @property
    def disks(self) -> list[DiskInfo]:
        return list(self.discovery.disks) if self.discovery else []

    @property
    def live_source(self):
        return self.discovery.live_source if self.discovery else None

    @property
    def os_detection(self):
        return self.discovery.os_detection if self.discovery else None

    @property
    def detected_oses(self) -> list[DetectedOS]:
        if not self.discovery:
            return []
        return [
            o
            for o in self.discovery.os_detection.oses
            if o.kind in ("windows", "linux")
        ]

    def disk(self, path: str | None = None) -> DiskInfo | None:
        target = path or self.disk_path
        return next((d for d in self.disks if d.path == target), None)

    def disks_for_mode(self, mode: InstallationMode | None = None) -> list[DiskInfo]:
        mode = mode or self.mode
        eligible = [d for d in self.disks if d.eligible]
        if mode == InstallationMode.USB_INSTALL:
            return [
                d
                for d in eligible
                if d.kind == DiskKind.USB
                and (self.live_source is None or d.path != self.live_source.disk_path)
            ]
        return [d for d in eligible if d.kind != DiskKind.USB]

    def oses_on_disk(self, disk_path: str | None = None) -> list[DetectedOS]:
        target = disk_path or self.disk_path
        return [o for o in self.detected_oses if o.disk_path == target]

    def oses_elsewhere(self, disk_path: str | None = None) -> list[DetectedOS]:
        target = disk_path or self.disk_path
        return [o for o in self.detected_oses if o.disk_path != target]

    def free_bytes_on_disk(self, disk_path: str | None = None) -> int:
        disk = self.disk(disk_path)
        if disk is None:
            return 0
        try:
            return sum(max(0, end - start) for start, end in free_ranges(disk))
        except InstallerError:
            return 0

    def mode_availability_reason(self, mode: InstallationMode) -> str:
        if mode == InstallationMode.USB_INSTALL:
            if not self.disks_for_mode(mode):
                return "No eligible separate USB storage device was detected."
            return ""
        if mode == InstallationMode.DUAL_BOOT:
            if not any(self.oses_for_mode(mode)):
                return "No installed Windows or Linux operating system was detected."
            return ""
        if mode == InstallationMode.MANUAL:
            if not self.disks_for_mode(mode):
                return "No eligible internal disk was detected."
            return ""
        if not self.disks_for_mode(mode):
            return "No eligible internal disk was detected."
        return ""

    def oses_for_mode(self, mode: InstallationMode) -> list[DetectedOS]:
        """Existing OSes relevant to dual-boot mode across all eligible disks."""
        if not self.discovery:
            return []
        eligible_paths = {d.path for d in self.disks_for_mode(mode)}
        return [o for o in self.detected_oses if o.disk_path in eligible_paths or not o.disk_path]

    # ------------------------------------------------------------------ plan
    def select_mode(self, mode: InstallationMode) -> None:
        if mode != self.mode:
            self.mode = mode
            self.disk_path = None
            self.plan = None
            self.plan_error = ""
            self.manual.clear()
            self.allow_os_overwrite = False

    def select_disk(self, disk_path: str) -> None:
        if disk_path != self.disk_path:
            self.disk_path = disk_path
            self.manual.clear()
            self.allow_os_overwrite = False
        self.rebuild_plan()

    def default_manual(self, disk_path: str | None = None) -> None:
        disk = self.disk(disk_path)
        self.manual.clear()
        if disk is None:
            return
        for part in disk.partitions:
            self.manual[part.path] = ("preserve", False)

    def set_manual(self, path: str, role: str, fmt: bool = False) -> None:
        self.manual[path] = (role, bool(fmt))
        self.allow_os_overwrite = False
        self.rebuild_plan()

    def rebuild_plan(self) -> bool:
        """Recompute ``self.plan`` for the current mode/disk. Returns success."""
        self.plan_error = ""
        disk = self.disk()
        if disk is None:
            self.plan = None
            self.plan_error = "Select a storage device first."
            return False
        try:
            if self.mode == InstallationMode.ERASE_DISK:
                self.plan = plan_erase_disk(
                    disk,
                    firmware=self.firmware,
                    os_result=self.os_detection,
                    options=self.layout,
                )
            elif self.mode == InstallationMode.USB_INSTALL:
                self.plan = plan_erase_disk(
                    disk,
                    firmware=self.firmware,
                    os_result=self.os_detection,
                    mode=InstallationMode.USB_INSTALL,
                    options=self.layout,
                )
            elif self.mode == InstallationMode.DUAL_BOOT:
                self.plan = plan_dual_boot(
                    disk,
                    firmware=self.firmware,
                    os_result=self.os_detection,
                    options=self.layout,
                )
            else:
                if not self.manual:
                    self.default_manual()
                assignments: list[ManualAssignment] = []
                for path, (role, fmt) in self.manual.items():
                    if role == "preserve":
                        continue
                    assignments.append(ManualAssignment(path=path, role=role, format=bool(fmt)))
                self.plan = build_manual_plan(
                    disk,
                    firmware=self.firmware,
                    os_result=self.os_detection,
                    assignments=assignments,
                    auto_free_space=self.auto_free_space,
                    allow_os_overwrite=self.allow_os_overwrite,
                    options=self.layout,
                )
            return True
        except InstallerError as exc:
            self.plan = None
            self.plan_error = str(exc)
            return False

    def needs_overwrite_confirmation(self) -> bool:
        """True when a manual plan failed only because of protected partitions."""
        if self.mode != InstallationMode.MANUAL or self.plan is not None or not self.plan_error:
            return False
        return "existing operating system" in self.plan_error.lower() or "populated efi" in self.plan_error.lower()

    def confirm_manual_overwrite(self) -> bool:
        if not self.needs_overwrite_confirmation():
            return False
        self.allow_os_overwrite = True
        return self.rebuild_plan()

    # ------------------------------------------------------------------ config
    def apply_language(self, code: str) -> None:
        for lang_code, name, locale in LANGUAGES:
            if lang_code == code or locale == code:
                self.language_code = lang_code
                self.language_name = name
                self.locale = locale
                return

    def apply_keyboard(self, layout: str, variant: str = "") -> None:
        if layout == "us-intl":
            self.keyboard_layout, self.keyboard_variant = "us", "intl"
        else:
            self.keyboard_layout, self.keyboard_variant = layout, variant

    def build_config(self) -> InstallConfig:
        if self.plan is None:
            raise ValidationError(self.plan_error or "No valid partition plan is available")
        if not self.disk_path:
            raise ValidationError("No target disk selected")
        return InstallConfig(
            mode=self.mode,
            disk_path=self.disk_path,
            plan=self.plan,
            firmware=self.firmware,
            locale=self.locale,
            language_name=self.language_name,
            keyboard_layout=self.keyboard_layout,
            keyboard_variant=self.keyboard_variant,
            timezone=self.timezone,
            username=self.username.strip(),
            full_name=self.full_name.strip(),
            hostname=self.hostname.strip(),
            password=self.password,
            persist_network=self.persist_network,
            version=self.version,
        )

    def summary_dict(self) -> dict[str, Any]:
        return {
            "mode": self.mode,
            "disk": self.disk(),
            "plan": self.plan,
            "firmware": self.firmware,
            "oses": self.oses_on_disk(),
            "oses_elsewhere": self.oses_elsewhere(),
        }


def human_size(value: int) -> str:
    if value < 0:
        return "0 B"
    units = ["B", "KiB", "MiB", "GiB", "TiB"]
    size = float(value)
    for unit in units:
        if size < 1024 or unit == units[-1]:
            if unit == "B":
                return f"{int(size)} B"
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TiB"
