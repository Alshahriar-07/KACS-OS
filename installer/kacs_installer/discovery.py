"""Read-only disk, live-medium and existing-OS discovery.

Nothing in this module formats, partitions or writes to a block device.  OS
probing uses temporary read-only mounts and falls back to metadata inspection
when a filesystem cannot be mounted.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from .command_runner import CommandRunner
from .errors import CommandError, DiscoveryError
from .install_log import InstallLogger
from .model import (
    BIOS_GRUB_GUID,
    ESP_GUID,
    DetectedOS,
    DiskInfo,
    DiskKind,
    FirmwareMode,
    LiveSource,
    OSDetectionResult,
    PartitionInfo,
    detect_firmware,
)

LINUX_FSTYPES = frozenset({"ext2", "ext3", "ext4", "xfs", "btrfs"})
WINDOWS_FSTYPES = frozenset({"ntfs", "ntfs3", "ntfs-3g", "fuseblk", "bitlocker"})
ESP_FSTYPES = frozenset({"vfat", "fat", "fat12", "fat16", "fat32", "msdos"})
ESP_LABELS = frozenset({"EFI", "ESP", "EFI SYSTEM", "SYSTEM", "EFI-BOOT"})
LIVE_MOUNT_HINTS = ("/run/live/medium", "/lib/live/mount/medium", "/cdrom")
LSBLK_COLUMNS = (
    "NAME,PATH,TYPE,SIZE,MODEL,SERIAL,TRAN,ROTA,RM,RO,PTTYPE,PARTTYPE,"
    "PARTLABEL,FSTYPE,LABEL,UUID,MOUNTPOINTS,PKNAME"
)


def _as_bool(value) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    return str(value).strip().lower() in ("1", "true", "yes")


def _decode_mount(value: str) -> str:
    return (
        value.replace("\\040", " ")
        .replace("\\011", "\t")
        .replace("\\012", "\n")
        .replace("\\134", "\\")
    )


def parse_proc_mounts(text: str) -> list[tuple[str, str, str]]:
    """Return (source, mountpoint, fstype) tuples from /proc/mounts text."""
    mounts: list[tuple[str, str, str]] = []
    for line in text.splitlines():
        fields = line.split()
        if len(fields) < 3:
            continue
        mounts.append((_decode_mount(fields[0]), _decode_mount(fields[1]), fields[2]))
    return mounts


def _mountpoints_from_lsblk(value) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(v) for v in value if v]
    text = str(value).strip()
    if not text:
        return []
    return [part.strip() for part in text.splitlines() if part.strip()]


def _partition_from_lsblk(raw: dict) -> PartitionInfo:
    fstype = str(raw.get("fstype") or "")
    label = str(raw.get("label") or "")
    parttype = str(raw.get("parttype") or "").lower()
    partlabel = str(raw.get("partlabel") or "")
    is_esp = parttype == ESP_GUID
    if not is_esp and fstype.lower() in ESP_FSTYPES:
        mountpoints = _mountpoints_from_lsblk(raw.get("mountpoints"))
        if label.upper() in ESP_LABELS or any(
            mp.rstrip("/").endswith(("/boot/efi", "/efi")) for mp in mountpoints
        ):
            is_esp = True
    number = 0
    name = str(raw.get("name") or "")
    match = re.search(r"(\d+)$", name)
    if match:
        number = int(match.group(1))
    return PartitionInfo(
        path=str(raw.get("path") or f"/dev/{name}"),
        name=name,
        number=number,
        start_bytes=int(raw.get("start") or 0) if raw.get("start") is not None else 0,
        size_bytes=int(raw.get("size") or 0),
        fstype=fstype,
        label=label,
        uuid=str(raw.get("uuid") or ""),
        parttype=parttype,
        partlabel=partlabel,
        mountpoints=_mountpoints_from_lsblk(raw.get("mountpoints")),
        disk_path="",
        pkname=str(raw.get("pkname") or ""),
        is_esp=is_esp,
        readonly=_as_bool(raw.get("ro", False)),
    )


def classify_disk(
    name: str,
    tran: str,
    rotational: bool,
    model: str = "",
    size_bytes: int = 0,
) -> DiskKind:
    tran_l = (tran or "").lower()
    name_l = (name or "").lower()
    model_l = (model or "").lower()
    if tran_l == "usb":
        return DiskKind.USB
    if tran_l == "nvme" or name_l.startswith("nvme"):
        return DiskKind.NVME
    if name_l.startswith(("loop", "ram", "zram", "nbd")):
        return DiskKind.VIRTUAL
    if name_l.startswith("vd") or "qemu" in model_l or "virtio" in model_l or "vmware" in model_l or "vbox" in model_l:
        return DiskKind.VIRTUAL
    if tran_l in ("sata", "ata", "scsi", "sas"):
        return DiskKind.HDD if rotational else DiskKind.SATA_SSD
    if rotational:
        return DiskKind.HDD
    return DiskKind.OTHER


def parse_lsblk(
    data: dict | str,
    *,
    include_loop: bool = False,
) -> list[DiskInfo]:
    """Parse `lsblk -J` output into DiskInfo objects (pure function)."""
    if isinstance(data, str):
        data = json.loads(data)
    if not isinstance(data, dict) or "blockdevices" not in data:
        raise DiscoveryError("Unexpected lsblk JSON output")
    disks: list[DiskInfo] = []
    for raw in data.get("blockdevices") or []:
        dev_type = str(raw.get("type") or "")
        name = str(raw.get("name") or "")
        path = str(raw.get("path") or f"/dev/{name}")
        if dev_type == "rom":
            continue
        if dev_type == "loop" and not include_loop:
            continue
        if dev_type not in ("disk", "loop"):
            continue
        if name.startswith(("ram", "zram", "nbd", "sr")) and not include_loop:
            continue
        if name.startswith(("ram", "zram", "nbd")):
            continue
        if dev_type == "loop" and not include_loop:
            continue
        tran = str(raw.get("tran") or "")
        rotational = _as_bool(raw.get("rota", False))
        removable = _as_bool(raw.get("rm", False))
        model = str(raw.get("model") or "").strip()
        # lsblk reports MBR as "dos"; the planner/partitioner use "msdos"
        # (matching parted's label name).  Normalise once at the boundary.
        ptype = str(raw.get("pttype") or "").lower()
        if ptype == "dos":
            ptype = "msdos"
        disk = DiskInfo(
            path=path,
            name=name,
            size_bytes=int(raw.get("size") or 0),
            model=model,
            serial=str(raw.get("serial") or "").strip(),
            tran=tran,
            rotational=rotational,
            removable=removable,
            readonly=_as_bool(raw.get("ro", False)),
            ptype=ptype,
            kind=classify_disk(name, tran, rotational, model),
        )
        def _walk(children: list[dict]) -> None:
            for child in children or []:
                ctype = str(child.get("type") or "")
                if ctype == "part":
                    part = _partition_from_lsblk(child)
                    part.disk_path = path
                    part.pkname = part.pkname or name
                    nested = child.get("children") or []
                    if nested and not part.fstype:
                        part.fstype = "container"
                    disk.partitions.append(part)
                    # MBR extended containers can hold logical partitions; keep
                    # both the container extent and its children so no free-space
                    # calculation can mistake the container for unallocated space.
                    _walk(nested)

        _walk(raw.get("children") or [])
        disk.partitions.sort(key=lambda p: (p.start_bytes, p.number))
        disks.append(disk)
    return disks


class MountInspector:
    """Read-only inspection of a filesystem via a temporary mount.

    If the partition is already mounted, its existing mountpoint is inspected
    read-only (no new mount is performed).
    """

    def __init__(self, runner: CommandRunner, logger: InstallLogger | None = None):
        self.runner = runner
        self.logger = logger

    def _mount(self, partition: PartitionInfo, target: str) -> bool:
        fstype = partition.fstype.lower()
        mountpoint = next((m for m in partition.mountpoints if m), None)
        if mountpoint and os.path.ismount(mountpoint):
            return False  # Already available; do not mount or unmount it.
        os.makedirs(target, exist_ok=True)
        if fstype in WINDOWS_FSTYPES:
            if fstype == "bitlocker":
                raise CommandError("BitLocker volumes cannot be inspected without unlocking")
            ntfs3g = shutil.which("ntfs-3g")
            if ntfs3g:
                args = [ntfs3g, "-o", "ro", partition.path, target]
            else:
                args = ["mount", "-t", "ntfs3", "-o", "ro", partition.path, target]
        elif fstype.startswith("ext"):
            args = ["mount", "-o", "ro,noload", partition.path, target]
        else:
            args = ["mount", "-o", "ro", partition.path, target]
        result = self.runner.run(args, check=False, timeout=60)
        if result.returncode != 0:
            if self.logger:
                self.logger.debug(
                    f"Read-only probe mount failed for {partition.path}: "
                    f"{(result.stderr or result.stdout).strip()[-300:]}"
                )
            return False
        return True

    def inspect(self, partition: PartitionInfo, callback: Callable[[Path], None]) -> bool:
        """Run callback(mountpoint) while partition is mounted read-only.

        Returns True if the filesystem was accessible.  Always cleans up a
        temporary mount and never modifies the filesystem.
        """
        existing = next((m for m in partition.mountpoints if m), None)
        if existing and os.path.ismount(existing):
            try:
                callback(Path(existing))
                return True
            except OSError:
                return False
        temp = tempfile.mkdtemp(prefix="kacs-probe-")
        mounted = False
        try:
            mounted = self._mount(partition, temp)
            if not mounted:
                return False
            try:
                callback(Path(temp))
                return True
            except OSError:
                return False
        finally:
            if mounted:
                self.runner.run(["umount", temp], check=False, timeout=60)
            try:
                os.rmdir(temp)
            except OSError:
                pass


def _read_os_release(root: Path) -> tuple[str, str]:
    path = root / "etc" / "os-release"
    if not path.is_file():
        return "", ""
    values: dict[str, str] = {}
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return "", ""
    for line in text.splitlines():
        if "=" not in line or line.lstrip().startswith("#"):
            continue
        key, value = line.split("=", 1)
        value = value.strip().strip('"').strip("'")
        values[key.strip()] = _decode_mount(value)
    name = values.get("NAME") or values.get("ID") or "Linux"
    version = values.get("VERSION_ID") or values.get("VERSION") or ""
    pretty = values.get("PRETTY_NAME")
    if pretty and not version:
        version = pretty
    return name, version


class OSDetector:
    """Detect installed operating systems without modifying any partition."""

    def __init__(
        self,
        inspector: MountInspector,
        logger: InstallLogger | None = None,
    ):
        self.inspector = inspector
        self.logger = logger

    def _inspect_linux(self, part: PartitionInfo) -> DetectedOS | None:
        found: dict[str, str] = {}

        def _visit(root: Path) -> None:
            name, version = _read_os_release(root)
            if name:
                found["name"] = name
                found["version"] = version

        accessible = self.inspector.inspect(part, _visit)
        if accessible and found.get("name"):
            return DetectedOS(
                kind="linux",
                name=found["name"],
                version=found.get("version", ""),
                disk_path=part.disk_path,
                partition_path=part.path,
                evidence=f"{part.fstype} filesystem with /etc/os-release ({part.label or 'no label'})",
            )
        return None

    def _inspect_windows(self, part: PartitionInfo) -> DetectedOS | None:
        found: dict[str, str] = {}

        def _visit(root: Path) -> None:
            windows = root / "Windows"
            system32 = windows / "System32"
            if system32.is_dir():
                markers = [
                    "ntoskrnl.exe",
                    "winload.efi",
                    "winload.exe",
                    "config/SYSTEM",
                    "config/SOFTWARE",
                ]
                existing = [m for m in markers if (system32 / m).exists()]
                if existing:
                    found["name"] = "Windows"
                    found["evidence"] = f"{part.fstype} filesystem; Windows/System32 markers: {', '.join(existing)}"
                    return
            if (root / "bootmgr").exists() and (root / "Boot").is_dir():
                found["name"] = "Windows"
                found["evidence"] = f"{part.fstype} filesystem; bootmgr and Boot directory present"

        accessible = self.inspector.inspect(part, _visit)
        if accessible and found.get("name"):
            return DetectedOS(
                kind="windows",
                name=found["name"],
                version="",
                disk_path=part.disk_path,
                partition_path=part.path,
                evidence=found.get("evidence", "Windows installation"),
            )
        return None

    def _inspect_esp(self, part: PartitionInfo) -> DetectedOS | None:
        found: dict[str, list[str]] = {"dirs": []}

        def _visit(root: Path) -> None:
            efi = root / "EFI"
            if efi.is_dir():
                found["dirs"] = sorted(p.name for p in efi.iterdir() if p.is_dir())
                found["microsoft"] = str(
                    int((efi / "Microsoft" / "Boot" / "bootmgfw.efi").is_file())
                )
                found["boot_fallback"] = str(int((efi / "BOOT" / "BOOTX64.EFI").is_file()))

        accessible = self.inspector.inspect(part, _visit)
        if accessible and found["dirs"]:
            return DetectedOS(
                kind="efi",
                name="EFI System Partition",
                version="",
                disk_path=part.disk_path,
                partition_path=part.path,
                evidence=(
                    "EFI directories: "
                    + ", ".join(found["dirs"])
                    + ("; Microsoft boot manager present" if found.get("microsoft") == "1" else "")
                ),
            )
        return None

    def detect(self, disks: list[DiskInfo], *, os_prober: bool = False) -> OSDetectionResult:
        result = OSDetectionResult()
        esp_paths: set[str] = set()
        seen_os_paths: set[str] = set()
        for disk in disks:
            for part in disk.partitions:
                if part.is_live or disk.is_live_source or part.readonly:
                    continue
                if part.is_esp:
                    result.esp_partitions.append(part)
                    esp_paths.add(part.path)
                    efi_os = self._inspect_esp(part)
                    if efi_os:
                        result.oses.append(efi_os)
                    continue
                fstype = part.fstype.lower()
                if fstype in ("bitlocker",):
                    result.oses.append(
                        DetectedOS(
                            kind="windows",
                            name="Windows (BitLocker encrypted)",
                            disk_path=disk.path,
                            partition_path=part.path,
                            evidence=f"BitLocker volume {part.path}; cannot inspect without unlocking",
                        )
                    )
                    seen_os_paths.add(part.path)
                    continue
                if fstype in LINUX_FSTYPES:
                    os_info = self._inspect_linux(part)
                    if os_info:
                        result.oses.append(os_info)
                        seen_os_paths.add(part.path)
                elif fstype in WINDOWS_FSTYPES:
                    os_info = self._inspect_windows(part)
                    if os_info:
                        result.oses.append(os_info)
                        seen_os_paths.add(part.path)
        if os_prober:
            for extra in self._run_os_prober():
                if extra.partition_path in seen_os_paths:
                    continue
                if extra.partition_path in esp_paths:
                    continue
                result.oses.append(extra)
                seen_os_paths.add(extra.partition_path)
        # Stable ordering: OSes before EFI notes; Windows then Linux then EFI.
        order = {"windows": 0, "linux": 1, "efi": 2}
        result.oses.sort(key=lambda o: (order.get(o.kind, 9), o.disk_path, o.partition_path))
        return result

    def _run_os_prober(self) -> list[DetectedOS]:
        if not shutil.which("os-prober"):
            return []
        runner = self.inspector.runner
        res = runner.run(["os-prober"], check=False, timeout=90)
        found: list[DetectedOS] = []
        for line in (res.stdout or "").splitlines():
            fields = line.split(":")
            if len(fields) < 3:
                continue
            device, label, os_type = fields[0].strip(), fields[1].strip(), fields[2].strip()
            if not device.startswith("/dev/") or os_type.lower() == "efi":
                continue
            lowered = f"{label} {os_type}".lower()
            if "windows" in lowered:
                kind = "windows"
            elif "linux" in lowered or "kali" in lowered or "debian" in lowered or "ubuntu" in lowered:
                kind = "linux"
            else:
                continue
            name = os_type if os_type else label
            if label and label.lower() not in name.lower():
                name = f"{name} ({label})"
            found.append(
                DetectedOS(
                    kind=kind,
                    name=name,
                    disk_path="",
                    partition_path=device,
                    evidence=f"os-prober: {label or os_type}",
                )
            )
        return found


def find_live_source(
    disks: list[DiskInfo],
    *,
    mounts: list[tuple[str, str, str]],
    cmdline: str = "",
    live_medium_exists: bool = True,
    device_prefix: str = "/dev/",
) -> LiveSource:
    """Identify the disk/partition backing the currently running live system.

    This is a safety-critical guard: any disk that carries the live medium is
    marked and excluded from installation targets.
    """
    source = LiveSource()
    reasons: list[str] = []
    candidate_devices: list[str] = []
    medium_mount: str | None = None

    for dev, mountpoint, _fstype in mounts:
        if mountpoint in LIVE_MOUNT_HINTS:
            if not medium_mount:
                medium_mount = mountpoint
            if dev.startswith(device_prefix):
                candidate_devices.append(dev)
                reasons.append(f"live medium mounted at {mountpoint} from {dev}")

    if live_medium_exists:
        source.medium_mount = medium_mount or "/run/live/medium"
        if not medium_mount:
            reasons.append("live medium directory present but mount source not found in /proc/mounts")
    else:
        source.medium_mount = medium_mount

    # bootfrom= and fromiso= kernel parameters (live-boot).
    for m in re.finditer(r"(?:^|\s)(?:bootfrom|fromiso)=([^\s]+)", cmdline or ""):
        value = m.group(1)
        dev = value.split("/", 2)[0] if value.startswith("/dev/") else ""
        if dev.startswith("/dev/"):
            candidate_devices.append(dev)
            reasons.append(f"kernel command line references {value}")

    by_path: dict[str, tuple[DiskInfo, PartitionInfo | None]] = {}
    for disk in disks:
        by_path[disk.path] = (disk, None)
        for part in disk.partitions:
            by_path[part.path] = (disk, part)

    for dev in candidate_devices:
        resolved = _resolve_device(dev, by_path)
        if resolved is None:
            # Optical or otherwise unlisted live device: protect the path only.
            if not source.device:
                source.device = dev
            continue
        disk, part = resolved
        disk.is_live_source = True
        if reasons:
            disk.live_reasons = sorted(set(disk.live_reasons + reasons))
        if part is not None:
            part.is_live = True
            if not source.partition_path:
                source.partition_path = part.path
        if not source.disk_path:
            source.disk_path = disk.path
        if not source.device:
            source.device = dev

    source.reasons = sorted(set(reasons))
    return source


def _resolve_device(
    device: str, by_path: dict[str, tuple[DiskInfo, PartitionInfo | None]]
) -> tuple[DiskInfo, PartitionInfo | None] | None:
    clean = device.split("[", 1)[0]
    candidates = [clean]
    try:
        real = os.path.realpath(clean)
        if real and real not in candidates:
            candidates.append(real)
    except OSError:
        pass
    for candidate in candidates:
        if candidate in by_path:
            return by_path[candidate]
    # Handle partition name only if it uniquely matches.
    tail = clean.rstrip("/").rsplit("/", 1)[-1]
    for path, value in by_path.items():
        if path.rsplit("/", 1)[-1] == tail:
            return value
    return None


@dataclass
class DiscoveryResult:
    disks: list[DiskInfo] = field(default_factory=list)
    live_source: LiveSource = field(default_factory=LiveSource)
    os_detection: OSDetectionResult = field(default_factory=OSDetectionResult)
    firmware: FirmwareMode = FirmwareMode.BIOS

    def eligible_disks(self) -> list[DiskInfo]:
        return [d for d in self.disks if d.eligible]

    def to_public_dict(self) -> dict:
        return {
            "firmware": self.firmware.value,
            "live_source": self.live_source.to_public_dict(),
            "disks": [d.to_public_dict() for d in self.disks],
            "os_detection": self.os_detection.to_public_dict(),
        }


class Discovery:
    """High-level discovery facade used by the CLI, GUI and engine."""

    def __init__(
        self,
        runner: CommandRunner | None = None,
        logger: InstallLogger | None = None,
        *,
        proc_mounts: str = "/proc/mounts",
        proc_cmdline: str = "/proc/cmdline",
        live_medium: str = "/run/live/medium",
        efi_path: str = "/sys/firmware/efi",
        include_loop: bool = False,
        include_os: bool = True,
        os_prober: bool = False,
        inspector: MountInspector | None = None,
    ):
        self.runner = runner or CommandRunner(logger)
        self.logger = logger
        self.proc_mounts = proc_mounts
        self.proc_cmdline = proc_cmdline
        self.live_medium = live_medium
        self.efi_path = efi_path
        self.include_loop = include_loop
        self.include_os = include_os
        self.os_prober = os_prober
        self.inspector = inspector or MountInspector(self.runner, logger)

    def _read_text(self, path: str) -> str:
        try:
            return Path(path).read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ""

    def list_disks(self) -> list[DiskInfo]:
        result = self.runner.run(
            ["lsblk", "-J", "-b", "-o", LSBLK_COLUMNS],
            check=True,
            timeout=30,
        )
        try:
            disks = parse_lsblk(result.stdout, include_loop=self.include_loop)
        except (json.JSONDecodeError, DiscoveryError) as exc:
            raise DiscoveryError(f"Could not parse lsblk output: {exc}") from exc
        for disk in disks:
            self._augment_from_parted(disk)
        return disks

    def _augment_from_parted(self, disk: DiskInfo) -> None:
        """Supplement lsblk with start offsets and flags reported by parted (read-only).

        lsblk does not expose partition start offsets, which are required for
        free-space calculations and matching newly created partitions to plan
        entries.  parted's machine-readable output is parsed here; failures are
        non-fatal and leave zero offsets (free-space planning then fails closed).
        """
        if not disk.partitions:
            return
        parted = shutil.which("parted")
        if not parted:
            return
        result = self.runner.run(
            [parted, "-m", "-s", disk.path, "unit", "B", "print"],
            check=False,
            timeout=30,
        )
        if result.returncode != 0:
            return
        by_number: dict[int, dict] = {}
        for line in (result.stdout or "").splitlines():
            line = line.strip().rstrip(";")
            fields = line.split(":")
            if len(fields) < 7 or not fields[0].isdigit():
                continue
            number = int(fields[0])

            def _bytes(value: str) -> int:
                value = value.strip().rstrip("B")
                try:
                    return int(value)
                except ValueError:
                    return 0

            start = _bytes(fields[1])
            end = _bytes(fields[2])
            size = _bytes(fields[3]) or max(0, end - start + 1)
            flags = {f.strip().lower() for f in fields[6].split(",") if f.strip()}
            by_number[number] = {"start": start, "size": size, "flags": flags}
            disk.ptype = disk.ptype or "gpt"
        for part in disk.partitions:
            info = by_number.get(part.number)
            if not info:
                continue
            if info["start"] > 0:
                part.start_bytes = info["start"]
            if info["size"] > 0:
                part.size_bytes = info["size"]
            flags = info["flags"]
            if "esp" in flags:
                part.is_esp = True
            elif "bios_grub" in flags:
                part.parttype = BIOS_GRUB_GUID
            elif disk.ptype == "msdos" and "boot" in flags and part.fstype.lower() in ESP_FSTYPES:
                if part.label.upper() in ESP_LABELS or part.size_bytes <= 1024**3:
                    part.is_esp = True

    def discover(self) -> DiscoveryResult:
        disks = self.list_disks()
        mounts = parse_proc_mounts(self._read_text(self.proc_mounts))
        cmdline = self._read_text(self.proc_cmdline)
        live = find_live_source(
            disks,
            mounts=mounts,
            cmdline=cmdline,
            live_medium_exists=Path(self.live_medium).exists(),
        )
        firmware = detect_firmware(self.efi_path)
        if self.include_os:
            detector = OSDetector(self.inspector, self.logger)
            os_detection = detector.detect(disks, os_prober=self.os_prober)
        else:
            os_detection = OSDetectionResult()
        if self.logger:
            self.logger.info(
                f"Discovery: firmware={firmware.value}, disks={len(disks)}, "
                f"live_disk={live.disk_path or 'none'}, "
                f"detected_os={[o.name for o in os_detection.oses if o.kind in ('windows', 'linux')]}"
            )
        return DiscoveryResult(
            disks=disks,
            live_source=live,
            os_detection=os_detection,
            firmware=firmware,
        )
