#!/usr/bin/env python3
"""STEP 04 installer integration test on disposable loop devices.

Runs inside the isolated Linux/Kali test environment as root.  It creates sparse
disk image files under a temporary directory, attaches them to loop devices and
exercises the real partition/filesystem backend (parted, wipefs, mkfs.vfat,
mkfs.ext4, mkswap, blkid, mount/umount).  It NEVER touches any non-loop block
device: every target path is checked to be one of the loop devices created by
this script.

Covered cases:
  * Erase Disk (UEFI/GPT): ESP + root + swap, wipe, format, resolve UUIDs.
  * Dual boot on GPT with an existing Linux partition and ESP: existing
    partitions/UUIDs/data are preserved; KACS is created only in free space.
  * Manual BIOS/MBR: reuse existing root and swap without wiping.
  * Live-source protection: a plan targeting the live loop disk is refused
    before any write and the partition table is unchanged.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "installer"))

from kacs_installer.command_runner import CommandRunner  # noqa: E402
from kacs_installer.errors import SafetyError  # noqa: E402
from kacs_installer.install_log import InstallLogger  # noqa: E402
from kacs_installer.model import (  # noqa: E402
    ESP_GUID,
    GIB,
    MIB,
    DetectedOS,
    ExecutionPermit,
    FirmwareMode,
    InstallationMode,
    LiveSource,
    OSDetectionResult,
    PartitionAction,
    PartitionRole,
    PartitionPlan,
    compute_partition_plan_digest,
)
from kacs_installer.partitioner import PartitionExecutor  # noqa: E402
from kacs_installer.planning import (  # noqa: E402
    ManualAssignment,
    build_manual_plan,
    plan_dual_boot,
    plan_erase_disk,
)


def run(args: list[str], *, check: bool = True, input_text: str | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        args,
        check=check,
        input=input_text,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


class LoopHarness:
    def __init__(self, workdir: Path):
        self.workdir = workdir
        self.devices: list[str] = []

    def create(self, name: str, size_bytes: int) -> str:
        image = self.workdir / f"{name}.img"
        with image.open("wb") as handle:
            handle.truncate(size_bytes)
        out = run(["losetup", "--find", "--partscan", "--show", str(image)]).stdout.strip()
        if not out.startswith("/dev/loop"):
            raise RuntimeError(f"Unexpected loop device from losetup: {out!r}")
        self.devices.append(out)
        return out

    def cleanup(self) -> None:
        for dev in reversed(self.devices):
            run(["partprobe", dev], check=False)
            run(["losetup", "-d", dev], check=False)
        self.devices.clear()


class GuardedExecutor(PartitionExecutor):
    """PartitionExecutor that refuses any device not created by the harness."""

    def __init__(self, runner, logger, allowed: set[str]):
        super().__init__(runner, logger, settle_attempts=30, settle_delay_s=0.25)
        self.allowed = allowed

    def apply_plan(self, plan, permit, **kwargs):
        if plan.disk_path not in self.allowed:
            raise AssertionError(f"Test attempted to operate on a non-loop device: {plan.disk_path}")
        return super().apply_plan(plan, permit, **kwargs)


def permit_for(plan: PartitionPlan) -> ExecutionPermit:
    return ExecutionPermit(
        authorization_digest="loop-integration-test",
        plan_digest=compute_partition_plan_digest(plan),
        disk_path=plan.disk_path,
        firmware=plan.firmware.value,
    )


def mount_readonly(path: str, target: Path) -> None:
    target.mkdir(parents=True, exist_ok=True)
    run(["mount", "-o", "ro", path, str(target)])


def umount(path: Path) -> None:
    run(["umount", str(path)], check=False)


def uuid_of(path: str) -> str:
    return run(["blkid", "-s", "UUID", "-o", "value", path]).stdout.strip()


def test_erase_uefi(harness: LoopHarness, runner: CommandRunner, logger: InstallLogger, allowed: set[str]) -> dict:
    dev = harness.create("erase-uefi", 12 * GIB)
    executor = GuardedExecutor(runner, logger, allowed)
    disk = executor.discover_disk(dev)
    # Empty image may have no partition table yet.
    plan = plan_erase_disk(disk, firmware=FirmwareMode.UEFI)
    resolved = executor.apply_plan(plan, permit_for(plan))
    by_role = {r.role: r for r in resolved}
    for role in (PartitionRole.ESP, PartitionRole.ROOT, PartitionRole.SWAP):
        assert role in by_role, f"missing resolved role {role}"
    assert by_role[PartitionRole.ESP].filesystem in ("vfat", "msdos"), by_role[PartitionRole.ESP].filesystem
    assert by_role[PartitionRole.ROOT].filesystem == "ext4", by_role[PartitionRole.ROOT].filesystem
    assert by_role[PartitionRole.SWAP].filesystem == "swap", by_role[PartitionRole.SWAP].filesystem
    assert all(r.uuid for r in resolved), f"missing UUID: {resolved}"
    assert plan.wipe_disk is True
    # Verify with blkid independent of the partitions we resolved.
    for role in (PartitionRole.ESP, PartitionRole.ROOT, PartitionRole.SWAP):
        r = by_role[role]
        fstype = run(["blkid", "-s", "TYPE", "-o", "value", r.path]).stdout.strip()
        assert fstype == r.filesystem, f"{r.path}: blkid {fstype!r} != {r.filesystem!r}"
    # Mount root and ESP briefly to prove they are usable filesystems.
    mnt = harness.workdir / "mnt-erase"
    mnt.mkdir()
    try:
        run(["mount", by_role[PartitionRole.ROOT].path, str(mnt)])
        marker = mnt / "kacs-test-marker"
        marker.write_text("ok\n", encoding="utf-8")
        assert marker.read_text(encoding="utf-8").strip() == "ok"
    finally:
        umount(mnt)
    esp_mnt = harness.workdir / "mnt-esp"
    esp_mnt.mkdir()
    try:
        run(["mount", by_role[PartitionRole.ESP].path, str(esp_mnt)])
        (esp_mnt / "EFI" / "KACS").mkdir(parents=True)
    finally:
        umount(esp_mnt)
    return {
        "case": "erase_uefi",
        "device": dev,
        "table": "gpt",
        "resolved": {r.role.value: {"path": r.path, "fs": r.filesystem, "uuid": r.uuid} for r in resolved},
    }


def test_dual_boot_preserves_existing(
    harness: LoopHarness, runner: CommandRunner, logger: InstallLogger, allowed: set[str]
) -> dict:
    dev = harness.create("dual-boot", 14 * GIB)
    # Existing GPT: ESP (512 MiB) + Linux ext4 (4 GiB), leaving ~9.5 GiB free.
    run(
        [
            "parted", "-s", dev,
            "mklabel", "gpt",
            "unit", "MiB",
            "mkpart", "ESP", "fat32", "1", "513",
            "set", "1", "esp", "on",
            "mkpart", "ExistingLinux", "ext4", "513", "4609",
        ]
    )
    run(["partprobe", dev])
    time.sleep(1.0)
    executor = GuardedExecutor(runner, logger, allowed)
    disk = executor.discover_disk(dev)
    assert len(disk.partitions) == 2, disk.partitions
    esp_part = next(p for p in disk.partitions if p.is_esp)
    linux_part = next(p for p in disk.partitions if p.path != esp_part.path)
    run(["wipefs", "-a", esp_part.path], check=False)
    run(["mkfs.vfat", "-F", "32", "-n", "SYSTEM", esp_part.path])
    run(["wipefs", "-a", linux_part.path], check=False)
    run(["mkfs.ext4", "-F", "-q", "-L", "ExistingLinux", linux_part.path])
    # Put data on existing Linux partition.
    mnt = harness.workdir / "mnt-existing"
    mnt.mkdir()
    marker_text = "existing-linux-data-must-survive\n"
    try:
        run(["mount", linux_part.path, str(mnt)])
        (mnt / "existing-marker.txt").write_text(marker_text, encoding="utf-8")
    finally:
        umount(mnt)
    esp_uuid_before = uuid_of(esp_part.path)
    linux_uuid_before = uuid_of(linux_part.path)
    header_before = hashlib.sha256(Path(linux_part.path).read_bytes()[:1048576]).hexdigest()

    disk = executor.discover_disk(dev)
    os_result = OSDetectionResult(
        oses=[
            DetectedOS(
                kind="linux",
                name="Kali GNU/Linux",
                version="2026.4",
                disk_path=dev,
                partition_path=linux_part.path,
                evidence="loop test fixture",
            )
        ],
        esp_partitions=[p for p in disk.partitions if p.is_esp],
    )
    plan = plan_dual_boot(disk, firmware=FirmwareMode.UEFI, os_result=os_result)
    assert plan.wipe_disk is False
    assert not any(e.action in (PartitionAction.FORMAT, PartitionAction.DELETE) for e in plan.entries)
    preserved_paths = {e.path for e in plan.entries if e.action == PartitionAction.PRESERVE}
    assert linux_part.path in preserved_paths, preserved_paths
    resolved = executor.apply_plan(plan, permit_for(plan), os_result=os_result)
    # Existing partitions must be byte-for-byte unchanged in identity/content.
    assert uuid_of(esp_part.path) == esp_uuid_before
    assert uuid_of(linux_part.path) == linux_uuid_before
    header_after = hashlib.sha256(Path(linux_part.path).read_bytes()[:1048576]).hexdigest()
    assert header_before == header_after, "existing Linux partition header changed"
    mnt2 = harness.workdir / "mnt-existing-after"
    mnt2.mkdir()
    try:
        mount_readonly(linux_part.path, mnt2)
        assert (mnt2 / "existing-marker.txt").read_text(encoding="utf-8") == marker_text
    finally:
        umount(mnt2)
    roles = {r.role for r in resolved}
    assert PartitionRole.ROOT in roles and PartitionRole.ESP in roles, roles
    new_entries = [e for e in plan.entries if e.action == PartitionAction.CREATE]
    assert new_entries and all(e.start_bytes >= linux_part.end_bytes for e in new_entries)
    return {
        "case": "dual_boot_preserve",
        "device": dev,
        "existing_linux_uuid": linux_uuid_before,
        "existing_esp_uuid": esp_uuid_before,
        "created": [{"role": r.role.value, "path": r.path, "fs": r.filesystem, "uuid": r.uuid} for r in resolved if r.action == PartitionAction.CREATE],
    }


def test_manual_bios_reuse(
    harness: LoopHarness, runner: CommandRunner, logger: InstallLogger, allowed: set[str]
) -> dict:
    dev = harness.create("manual-bios", 8 * GIB)
    run(
        [
            "parted", "-s", dev,
            "mklabel", "msdos",
            "unit", "MiB",
            "mkpart", "primary", "ext4", "1", "5121",
            "mkpart", "primary", "linux-swap", "5121", "7169",
        ]
    )
    run(["partprobe", dev])
    time.sleep(1.0)
    executor = GuardedExecutor(runner, logger, allowed)
    disk = executor.discover_disk(dev)
    assert len(disk.partitions) == 2, disk.partitions
    root_part, swap_part = disk.partitions
    run(["wipefs", "-a", root_part.path], check=False)
    run(["mkfs.ext4", "-F", "-q", "-L", "OldRoot", root_part.path])
    run(["wipefs", "-a", swap_part.path], check=False)
    run(["mkswap", "-L", "OldSwap", swap_part.path])
    root_uuid = uuid_of(root_part.path)
    swap_uuid = uuid_of(swap_part.path)
    # Re-discover after formatting so filesystem types are current.
    disk = executor.discover_disk(dev)
    root_part, swap_part = disk.partitions
    plan = build_manual_plan(
        disk,
        firmware=FirmwareMode.BIOS,
        os_result=OSDetectionResult(),
        assignments=[
            ManualAssignment(root_part.path, "root", format=False),
            ManualAssignment(swap_part.path, "swap", format=False),
        ],
    )
    assert plan.wipe_disk is False
    resolved = executor.apply_plan(plan, permit_for(plan))
    assert uuid_of(root_part.path) == root_uuid
    assert uuid_of(swap_part.path) == swap_uuid
    by_role = {r.role: r for r in resolved}
    assert by_role[PartitionRole.ROOT].action == PartitionAction.REUSE
    assert by_role[PartitionRole.SWAP].action == PartitionAction.REUSE
    assert by_role[PartitionRole.ROOT].uuid == root_uuid
    assert by_role[PartitionRole.SWAP].uuid == swap_uuid
    return {
        "case": "manual_bios_reuse",
        "device": dev,
        "root_uuid": root_uuid,
        "swap_uuid": swap_uuid,
    }


def test_live_source_refusal(
    harness: LoopHarness, runner: CommandRunner, logger: InstallLogger, allowed: set[str]
) -> dict:
    dev = harness.create("live-source", 14 * GIB)
    run(
        [
            "parted", "-s", dev,
            "mklabel", "gpt",
            "unit", "MiB",
            "mkpart", "Existing", "ext4", "1", "4097",
        ]
    )
    run(["partprobe", dev])
    time.sleep(1.0)
    executor = GuardedExecutor(runner, logger, allowed)
    disk = executor.discover_disk(dev)
    before = run(["parted", "-m", "-s", dev, "unit", "B", "print"]).stdout
    plan = plan_erase_disk(disk, firmware=FirmwareMode.UEFI)
    live = LiveSource(disk_path=dev, medium_mount="/run/live/medium", reasons=["loop test"])
    try:
        executor.apply_plan(plan, permit_for(plan), live_source=live)
    except SafetyError as exc:
        assert "live" in str(exc).lower(), str(exc)
    else:
        raise AssertionError("apply_plan accepted the live source disk as a target")
    after = run(["parted", "-m", "-s", dev, "unit", "B", "print"]).stdout
    assert before == after, "partition table changed despite live-source refusal"
    return {"case": "live_source_refusal", "device": dev, "refused": True, "partition_table_unchanged": True}


def main() -> int:
    if os.geteuid() != 0:
        print("This integration test must run as root (loop devices).", file=sys.stderr)
        return 2
    for tool in ("losetup", "parted", "partprobe", "wipefs", "mkfs.vfat", "mkfs.ext4", "mkswap", "blkid", "lsblk"):
        if shutil.which(tool) is None:
            print(f"Missing required tool: {tool}", file=sys.stderr)
            return 2
    workdir = Path(tempfile.mkdtemp(prefix="kacs-installer-loop-"))
    harness = LoopHarness(workdir)
    logger = InstallLogger(workdir / "installer-loop-test.log")
    runner = CommandRunner(logger)
    results = []
    allowed: set[str] = set()
    try:
        # Pre-attach loop devices one test at a time; refresh allowed set.
        for fn in (test_erase_uefi, test_dual_boot_preserves_existing, test_manual_bios_reuse, test_live_source_refusal):
            before = set(harness.devices)
            # Each test creates its own device; allowed set is updated via callback below.
            harness.allowed_hook = allowed  # type: ignore[attr-defined]
            # We need the new loop device path inside allowed before apply_plan; run
            # the test with a wrapper that patches create().
            original_create = harness.create

            def create_and_allow(name: str, size_bytes: int, _orig=original_create, _allowed=allowed) -> str:
                dev = _orig(name, size_bytes)
                _allowed.add(dev)
                return dev

            harness.create = create_and_allow  # type: ignore[method-assign]
            entry = fn(harness, runner, logger, allowed)
            results.append(entry)
            print(f"PASS {entry['case']}: {json.dumps(entry, sort_keys=True)}", flush=True)
            harness.create = original_create  # type: ignore[method-assign]
            # Detach devices after each test so partitions do not linger.
            harness.cleanup()
            allowed.clear()
    finally:
        harness.cleanup()
        logger.close()
    summary = {"ok": True, "cases": results, "workdir": str(workdir)}
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
