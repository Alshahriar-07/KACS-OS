"""Permission-controlled partition table and filesystem operations.

Every destructive call requires an :class:`ExecutionPermit` created by the
install engine after phrase authorization, and the plan is validated against a
freshly discovered disk immediately before the first write.
"""

from __future__ import annotations

import json
import time

from .command_runner import CommandRunner
from .discovery import LSBLK_COLUMNS, parse_lsblk
from .errors import CommandError, SafetyError, ValidationError
from .install_log import InstallLogger
from .model import (
    ExecutionPermit,
    FirmwareMode,
    InstallationMode,
    OSDetectionResult,
    PartitionAction,
    PartitionInfo,
    PartitionPlan,
    PartitionRole,
    ResolvedPartition,
    compute_partition_plan_digest,
)
from .planning import validate_plan

SECTOR = 512


def _parted_layout(runner: CommandRunner, disk_path: str) -> dict[int, dict]:
    result = runner.run(
        ["parted", "-m", "-s", disk_path, "unit", "B", "print"],
        check=False,
        timeout=30,
    )
    layout: dict[int, dict] = {}
    if result.returncode != 0:
        return layout
    for line in (result.stdout or "").splitlines():
        fields = line.strip().rstrip(";").split(":")
        if len(fields) < 7 or not fields[0].isdigit():
            continue

        def _bytes(value: str) -> int:
            try:
                return int(value.strip().rstrip("B"))
            except ValueError:
                return 0

        layout[int(fields[0])] = {
            "start": _bytes(fields[1]),
            "size": _bytes(fields[3]) or max(0, _bytes(fields[2]) - _bytes(fields[1]) + 1),
            "flags": {f.strip().lower() for f in fields[6].split(",") if f.strip()},
        }
    return layout


class PartitionExecutor:
    def __init__(
        self,
        runner: CommandRunner,
        logger: InstallLogger | None = None,
        *,
        settle_attempts: int = 12,
        settle_delay_s: float = 0.5,
    ):
        self.runner = runner
        self.logger = logger
        self.settle_attempts = settle_attempts
        self.settle_delay_s = settle_delay_s

    # ------------------------------------------------------------------ helpers
    def _log(self, message: str) -> None:
        if self.logger:
            self.logger.info(message)

    def _reread(self, disk_path: str) -> None:
        self.runner.run(["partprobe", disk_path], check=False, timeout=60)
        self.runner.run(["udevadm", "settle", "--timeout=20"], check=False, timeout=30)

    def discover_disk(self, disk_path: str):
        result = self.runner.run(
            ["lsblk", "-J", "-b", "-o", LSBLK_COLUMNS, disk_path],
            check=True,
            timeout=30,
        )
        try:
            # The target path comes from an explicit, validated plan.  Include
            # loop devices here so virtual-disk integration tests and explicit
            # loop targets work; production discovery still hides loop devices.
            disks = parse_lsblk(result.stdout, include_loop=True)
        except (json.JSONDecodeError, ValidationError) as exc:
            raise CommandError(f"Could not parse lsblk output for {disk_path}: {exc}") from exc
        disk = next((d for d in disks if d.path == disk_path), None)
        if disk is None:
            raise SafetyError(f"Target disk {disk_path} no longer exists")
        layout = _parted_layout(self.runner, disk_path)
        for part in disk.partitions:
            info = layout.get(part.number)
            if info:
                if info["start"] > 0:
                    part.start_bytes = info["start"]
                if info["size"] > 0:
                    part.size_bytes = info["size"]
        return disk

    def _find_created_number(self, disk_path: str, start_bytes: int) -> int | None:
        for _ in range(self.settle_attempts):
            layout = _parted_layout(self.runner, disk_path)
            for number, info in layout.items():
                if info["start"] == start_bytes:
                    return number
            self._reread(disk_path)
            time.sleep(self.settle_delay_s)
        return None

    def _mkfs(self, entry, path: str) -> None:
        fs = entry.filesystem
        label = (entry.label or "")[:16]
        if entry.role == PartitionRole.ESP or fs == "vfat":
            self.runner.run(["wipefs", "-a", path], check=False, timeout=60)
            args = ["mkfs.vfat", "-F", "32"]
            if label:
                args += ["-n", label.replace(" ", "_")[:11]]
            args.append(path)
            self.runner.run(args, check=True, timeout=180)
        elif entry.role == PartitionRole.SWAP or fs == "swap":
            self.runner.run(["wipefs", "-a", path], check=False, timeout=60)
            args = ["mkswap"]
            if label:
                args += ["-L", label.replace(" ", "_")[:15]]
            args.append(path)
            self.runner.run(args, check=True, timeout=120)
        elif entry.role in (PartitionRole.ROOT, PartitionRole.HOME) or fs == "ext4":
            if fs not in ("ext4", ""):
                raise SafetyError(f"Unsupported filesystem creation request: {fs}")
            self.runner.run(["wipefs", "-a", path], check=False, timeout=60)
            args = ["mkfs.ext4", "-F", "-q"]
            if label:
                args += ["-L", label.replace(" ", "_")[:16]]
            args.append(path)
            self.runner.run(args, check=True, timeout=600)
        elif entry.role == PartitionRole.BIOS_GRUB:
            self.runner.run(["wipefs", "-a", path], check=False, timeout=60)
        else:
            raise SafetyError(f"Cannot create filesystem for role {entry.role.value}")

    # ------------------------------------------------------------------ execute
    def apply_plan(
        self,
        plan: PartitionPlan,
        permit: ExecutionPermit,
        *,
        os_result: OSDetectionResult | None = None,
        live_source=None,
    ) -> list[ResolvedPartition]:
        """Apply a validated, authorized partition plan and return resolved partitions."""
        if not isinstance(permit, ExecutionPermit) or not permit.authorization_digest:
            raise SafetyError("Destructive partition operations require explicit authorization")
        if permit.disk_path != plan.disk_path:
            raise SafetyError("Execution permit does not match the plan's target disk")
        if permit.plan_digest != compute_partition_plan_digest(plan):
            raise SafetyError("Execution permit does not match the current partition plan")
        disk = self.discover_disk(plan.disk_path)
        # Independent validation against a freshly discovered disk; the plan may
        # have been edited after discovery, and live status must be re-checked.
        validate_plan(plan, disk, os_result=os_result, live_source=live_source)

        if plan.wipe_disk:
            self._log(f"Wiping partition table and signatures on {disk.path}")
            self.runner.run(["wipefs", "-a", disk.path], check=True, timeout=120)
            self.runner.run(["parted", "-s", disk.path, "mklabel", plan.partition_table], check=True, timeout=60)
            self._reread(disk.path)
        else:
            creates = [e for e in plan.entries if e.action == PartitionAction.CREATE]
            if not disk.ptype:
                if disk.partitions:
                    raise SafetyError(f"Cannot create a partition table on {disk.path}: partitions exist")
                if creates:
                    self._log(f"Creating {plan.partition_table} partition table on blank disk {disk.path}")
                    self.runner.run(
                        ["parted", "-s", disk.path, "mklabel", plan.partition_table],
                        check=True,
                        timeout=60,
                    )
                    self._reread(disk.path)
            elif disk.ptype != plan.partition_table:
                if not disk.partitions and creates:
                    # A blank disk carrying only an empty table label can be
                    # re-labelled as part of an explicitly authorized plan.
                    self._log(
                        f"Re-labelling blank disk {disk.path} from {disk.ptype} to {plan.partition_table}"
                    )
                    self.runner.run(
                        ["parted", "-s", disk.path, "mklabel", plan.partition_table],
                        check=True,
                        timeout=60,
                    )
                    self._reread(disk.path)
                else:
                    raise SafetyError(
                        f"Partition table mismatch: disk {disk.path} is {disk.ptype}, plan expects "
                        f"{plan.partition_table}; refusing to change an existing table"
                    )

            for entry in plan.entries:
                if entry.action != PartitionAction.DELETE:
                    continue
                if entry.path is None:
                    raise SafetyError("Delete action requires a partition path")
                self._log(f"Deleting partition {entry.path} (number {entry.number})")
                self.runner.run(
                    ["parted", "-s", disk.path, "rm", str(entry.number)],
                    check=True,
                    timeout=60,
                )
                self._reread(disk.path)

            for entry in plan.entries:
                if entry.action != PartitionAction.FORMAT:
                    continue
                if entry.path is None:
                    raise SafetyError("Format action requires a partition path")
                self._log(f"Formatting {entry.path} as {entry.filesystem or entry.role.value}")
                self._mkfs(entry, entry.path)

        # Create new partitions in ascending offset order.
        for entry in sorted(
            (e for e in plan.entries if e.action == PartitionAction.CREATE),
            key=lambda e: e.start_bytes,
        ):
            start_s = entry.start_bytes // SECTOR
            end_s = entry.end_bytes // SECTOR - 1
            if end_s < start_s:
                raise ValidationError(f"Invalid geometry for {entry.role.value} partition")
            if plan.partition_table == "gpt":
                fs_arg = {
                    "esp": "fat32",
                    "root": "ext4",
                    "home": "ext4",
                    "swap": "linux-swap",
                    "bios_grub": "ext4",
                }.get(entry.role.value, "ext4")
                name = entry.label or f"KACS_{entry.role.value.upper()}"
                args = [
                    "parted", "-s", disk.path, "unit", "s", "mkpart",
                    name[:36], fs_arg, f"{start_s}s", f"{end_s}s",
                ]
            else:
                fs_arg = {
                    "esp": "fat32",
                    "root": "ext4",
                    "home": "ext4",
                    "swap": "linux-swap",
                    "bios_grub": "ext4",
                }.get(entry.role.value, "ext4")
                args = [
                    "parted", "-s", disk.path, "unit", "s", "mkpart",
                    "primary", fs_arg, f"{start_s}s", f"{end_s}s",
                ]
            self._log(
                f"Creating {entry.role.value} partition at {entry.start_bytes} "
                f"({entry.size_bytes} bytes)"
            )
            self.runner.run(args, check=True, timeout=60)
            self._reread(disk.path)
            actual_number = self._find_created_number(disk.path, entry.start_bytes)
            if actual_number is None:
                raise CommandError(
                    f"New {entry.role.value} partition did not appear in the partition table "
                    f"after creation at offset {entry.start_bytes}"
                )
            if plan.partition_table == "gpt":
                if entry.role == PartitionRole.ESP:
                    self.runner.run(
                        ["parted", "-s", disk.path, "set", str(actual_number), "esp", "on"],
                        check=True,
                        timeout=60,
                    )
                elif entry.role == PartitionRole.BIOS_GRUB:
                    if "bios_grub" not in _parted_layout(self.runner, disk.path).get(actual_number, {}).get("flags", set()):
                        self.runner.run(
                            ["parted", "-s", disk.path, "set", str(actual_number), "bios_grub", "on"],
                            check=True,
                            timeout=60,
                        )
            elif entry.role == PartitionRole.ESP:
                self.runner.run(
                    ["parted", "-s", disk.path, "set", str(actual_number), "boot", "on"],
                    check=True,
                    timeout=60,
                )
            self._reread(disk.path)

        # Resolve created partition paths by offset, then format them.
        disk = self.discover_disk(plan.disk_path)
        by_offset = {p.start_bytes: p for p in disk.partitions}
        for entry in sorted(
            (e for e in plan.entries if e.action == PartitionAction.CREATE),
            key=lambda e: e.start_bytes,
        ):
            part = by_offset.get(entry.start_bytes)
            if part is None:
                raise CommandError(
                    f"Could not resolve created {entry.role.value} partition at offset {entry.start_bytes}"
                )
            if entry.role != PartitionRole.BIOS_GRUB:
                self._mkfs(entry, part.path)
            entry.path = part.path
            entry.number = part.number

        self._reread(plan.disk_path)
        disk = self.discover_disk(plan.disk_path)
        by_offset = {p.start_bytes: p for p in disk.partitions}
        by_path = {p.path: p for p in disk.partitions}
        resolved: list[ResolvedPartition] = []
        active = [
            e
            for e in plan.entries
            if e.action in (PartitionAction.CREATE, PartitionAction.FORMAT, PartitionAction.REUSE)
        ]
        for entry in active:
            if entry.action == PartitionAction.CREATE:
                part = by_offset.get(entry.start_bytes)
            else:
                part = by_path.get(entry.path or "")
            if part is None:
                raise CommandError(
                    f"Partition for role {entry.role.value} ({entry.path or entry.start_bytes}) is missing after apply"
                )
            filesystem = part.fstype if part.fstype else entry.filesystem
            uuid = part.uuid
            if not uuid or not part.fstype:
                probe = self.runner.run(
                    ["blkid", "-o", "export", part.path], check=False, timeout=30
                )
                values = {}
                for line in (probe.stdout or "").splitlines():
                    if "=" in line:
                        k, v = line.split("=", 1)
                        values[k] = v
                uuid = uuid or values.get("UUID", "")
                if not filesystem:
                    filesystem = values.get("TYPE", "")
                if part.fstype == "" and filesystem:
                    part.fstype = filesystem
            resolved.append(
                ResolvedPartition(
                    role=entry.role,
                    action=entry.action,
                    path=part.path,
                    size_bytes=part.size_bytes,
                    start_bytes=part.start_bytes,
                    number=part.number,
                    filesystem=filesystem,
                    mountpoint=entry.mountpoint,
                    label=entry.label or part.label,
                    uuid=uuid,
                    parttype=part.parttype,
                    keep_data=entry.keep_data or entry.action == PartitionAction.REUSE,
                )
            )
        # Make sure every role needed by later stages exists exactly once.
        for role in (PartitionRole.ROOT, PartitionRole.ESP, PartitionRole.HOME, PartitionRole.SWAP):
            found = [r for r in resolved if r.role == role]
            if len(found) > 1:
                raise CommandError(f"Multiple resolved partitions for role {role.value}")
        if not any(r.role == PartitionRole.ROOT for r in resolved):
            raise CommandError("Root partition is missing after partition apply")
        if plan.firmware == FirmwareMode.UEFI and not any(r.role == PartitionRole.ESP for r in resolved):
            raise CommandError("EFI System Partition is missing after partition apply")
        return resolved
