"""STEP 03 scenarios 6-10: host read-only, workspace permissions, disconnection,
filesystem compatibility, destructive-operation protection, plus CLI/UI checks."""

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from storage.kacs_storage import (
    ConfirmationRequired,
    DestructiveOperationBlocked,
    HostAccessManager,
    HostAccessMode,
    LiveMediumProtected,
    OperationFailed,
    PermissionDenied,
    StorageMode,
    StorageOperations,
    StorageService,
    UnsafeFilesystemChecker,
    UnsafeFilesystemError,
    WORKSPACE_DIRS,
    WORKSPACE_PHRASE,
    create_workspace,
    filesystem_compatibility,
)
from storage.kacs_storage import cli
from storage.kacs_storage.models import FilesystemSafety, HostPermission, Partition
from storage.kacs_storage.runner import CommandResult
from storage.kacs_storage.safety import targets_running_medium

from .support import (
    FakeRunner,
    LIVE_CMDLINE_TEMP,
    LIVE_MOUNTS,
    host_disk_devices,
    installed_disk_devices,
    live_usb_devices,
    make_detector,
    part,
    disk,
    tmp_mount_dir,
)


def default_ops(args: list[str]):
    if args and args[0] == "ntfsinfo":
        return (0, "MFT ... clean volume", "")
    if args and args[0] == "smartctl":
        return (0, json.dumps({"smart_status": {"passed": True}, "temperature": {"current": 35}, "device": {"name": args[-1]}}), "")
    return (0, "", "")


def external_usb_devices(*, mounted: bool = False, mountpoint: str = "/media/usb") -> list[dict]:
    return [
        disk(
            "sdc",
            size=32_000_000_000,
            tran="usb",
            rm=True,
            model="USB Data Stick",
            children=[part("sdc1", size=30_000_000_000, fstype="ext4", label="DATA", mounts=[mountpoint] if mounted else [])],
        )
    ]


class ServiceHarness(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def make_service(
        self,
        devices: list[dict],
        *,
        cmdline: str = "",
        mounts: str = "",
        conf_texts: dict[str, str] | None = None,
        state_file: Path | None = None,
        op_handler=None,
    ) -> tuple[StorageService, FakeRunner, Path]:
        detector, _ = make_detector(devices, cmdline=cmdline, mounts=mounts, conf_texts=conf_texts)
        handler = op_handler or default_ops
        op_runner = FakeRunner(handler)
        state = state_file or (self.root / "state" / "permissions.json")
        service = StorageService(
            detector=detector,
            permissions=HostAccessManager(state),
            operations=StorageOperations(op_runner),
            fs_checker=UnsafeFilesystemChecker(op_runner),
        )
        return service, op_runner, state


class HostReadOnlyTests(ServiceHarness):
    def test_scenario_6_host_storage_denied_by_default_and_read_only_after_permission(self) -> None:
        service, op_runner, state_file = self.make_service(host_disk_devices(fstype="ext4", label="DATA"))
        snap = service.get_snapshot()
        self.assertEqual(snap.host_permission.mode, HostAccessMode.USB_ONLY)
        plan = service.plan_mount("/dev/sda1")
        self.assertFalse(plan["decision"]["allowed"])
        self.assertIn("USB Only Mode", plan["decision"]["reason"])
        self.assertFalse(state_file.exists())

        with self.assertRaises(PermissionDenied):
            service.mount_partition("/dev/sda1", self.root, confirm=True)
        self.assertEqual([c for c in op_runner.calls if c[0] == "mount"], [])

        with self.assertRaises(ConfirmationRequired):
            service.grant_safe_read("/dev/sda1", confirm=False)
        self.assertFalse(state_file.exists())

        permission = service.grant_safe_read("/dev/sda1", confirm=True, note="read-only host data")
        self.assertEqual(permission.mode, HostAccessMode.SAFE_READ)
        self.assertTrue(permission.host_access_granted)
        self.assertFalse(permission.host_write_allowed)
        self.assertTrue(state_file.exists())
        self.assertEqual(HostAccessManager(state_file).load().mode, HostAccessMode.SAFE_READ)

        plan = service.plan_mount("/dev/sda1")
        self.assertTrue(plan["decision"]["allowed"])
        self.assertEqual(plan["decision"]["mode"], "ro")
        self.assertIn("ro", plan["decision"]["options"])
        self.assertIn("noexec", plan["decision"]["options"])
        self.assertFalse(plan["decision"]["requires_workspace"])
        self.assertIn("read-only", plan["decision"]["reason"].lower())

        mount_dir = tmp_mount_dir(self.root)
        with self.assertRaises(ConfirmationRequired):
            service.mount_partition("/dev/sda1", mount_dir, confirm=False)
        self.assertEqual([c for c in op_runner.calls if c[0] == "mount"], [])

        result = service.mount_partition("/dev/sda1", mount_dir, confirm=True)
        self.assertEqual(result["mode"], "ro")
        mount_calls = [c for c in op_runner.calls if c[0] == "mount"]
        self.assertEqual(len(mount_calls), 1)
        self.assertEqual(mount_calls[0][:3], ["mount", "-o", "ro,nosuid,nodev,noexec"])
        self.assertEqual(mount_calls[0][3:], ["/dev/sda1", str(mount_dir)])

        # Revoke returns to USB Only Mode; state persists across manager instances.
        with self.assertRaises(ConfirmationRequired):
            service.revoke_host_access(confirm=False)
        self.assertEqual(service.plan_mount("/dev/sda1")["decision"]["mode"], "ro")
        revoked = service.revoke_host_access(confirm=True)
        self.assertEqual(revoked.mode, HostAccessMode.USB_ONLY)
        self.assertEqual(HostAccessManager(state_file).load().mode, HostAccessMode.USB_ONLY)
        self.assertFalse(service.plan_mount("/dev/sda1")["decision"]["allowed"])

    def test_external_usb_storage_is_read_only_by_default(self) -> None:
        service, op_runner, _ = self.make_service(external_usb_devices(mounted=False))
        snap = service.get_snapshot()
        self.assertEqual(snap.devices[0].kind.value, "external_storage")
        plan = service.plan_mount("/dev/sdc1")
        self.assertTrue(plan["decision"]["allowed"])
        self.assertEqual(plan["decision"]["mode"], "ro")
        mount_dir = tmp_mount_dir(self.root)
        result = service.mount_partition("/dev/sdc1", mount_dir, confirm=True)
        self.assertEqual(result["mode"], "ro")
        mount_call = [c for c in op_runner.calls if c[0] == "mount"][0]
        self.assertIn("ro", mount_call[2].split(","))

    def test_permission_must_match_the_device(self) -> None:
        service, _, _ = self.make_service(host_disk_devices(fstype="ext4", label="DATA"))
        service.grant_safe_read("/dev/sda", confirm=True)
        # Device-level grant covers partitions on the approved device.
        self.assertTrue(service.plan_mount("/dev/sda1")["decision"]["allowed"])
        service.grant_safe_read("/dev/sda", confirm=True)  # replace with another device test via direct manager
        manager = HostAccessManager(self.root / "other.json")
        manager.grant_workspace("/dev/sdb", confirm=True, phrase=WORKSPACE_PHRASE)
        permission = manager.load()
        device = service.get_snapshot().devices[0]
        partition = service.get_snapshot().find_partition("/dev/sda1")
        assert partition is not None
        decision = manager.decide_mount(partition, device, permission)
        self.assertFalse(decision.allowed)
        self.assertIn("does not include", decision.reason)

    def test_live_medium_always_denied_for_mount_and_protected_for_device_actions(self) -> None:
        service, op_runner, _ = self.make_service(
            live_usb_devices(),
            cmdline=LIVE_CMDLINE_TEMP,
            mounts=LIVE_MOUNTS,
        )
        permission = HostPermission(mode=HostAccessMode.WORKSPACE, device_paths=["/dev/sdb1", "/dev/sdb"])
        service.apply_permission(permission)
        part_live = service.get_snapshot().find_partition("/dev/sdb1")
        assert part_live is not None
        self.assertTrue(part_live.is_running_medium)
        decision = service.permissions.decide_mount(
            part_live,
            service.get_snapshot().devices[0],
            permission,
            FilesystemSafety(True, "safe", []),
        )
        self.assertFalse(decision.allowed)
        self.assertIn("running live medium", decision.reason)

        with self.assertRaises(LiveMediumProtected):
            service.mount_partition("/dev/sdb1", self.root, confirm=True)
        with self.assertRaises(LiveMediumProtected):
            service.unmount("/run/live/medium", confirm=True)
        with self.assertRaises(LiveMediumProtected):
            service.safe_remove("/dev/sdb", confirm=True)
        with self.assertRaises(LiveMediumProtected):
            service.eject("/dev/sdb", confirm=True)
        with self.assertRaises(LiveMediumProtected):
            service.grant_workspace("/dev/sdb1", confirm=True, phrase=WORKSPACE_PHRASE)
        self.assertEqual(op_runner.calls, [])


class FilesystemCompatibilityTests(ServiceHarness):
    def test_scenario_9_filesystem_compatibility_matrix(self) -> None:
        ext4 = filesystem_compatibility("EXT4")
        self.assertTrue(ext4["readable"])
        self.assertTrue(ext4["workspace_writable"])
        ntfs = filesystem_compatibility("ntfs3")
        self.assertTrue(ntfs["readable"])
        self.assertTrue(ntfs["workspace_writable"])
        for fs in ("xfs", "btrfs", "f2fs", "vfat", "exfat"):
            self.assertTrue(filesystem_compatibility(fs)["workspace_writable"], fs)
        iso = filesystem_compatibility("iso9660")
        self.assertTrue(iso["readable"])
        self.assertFalse(iso["workspace_writable"])
        squash = filesystem_compatibility("squashfs")
        self.assertTrue(squash["readable"])
        self.assertFalse(squash["workspace_writable"])
        zfs = filesystem_compatibility("zfs")
        self.assertFalse(zfs["readable"])
        self.assertFalse(zfs["workspace_writable"])
        unknown = filesystem_compatibility("")
        self.assertFalse(unknown["readable"])
        self.assertFalse(unknown["known"])

    def test_ntfs_checks_fail_closed_for_hibernation_dirty_and_unknown(self) -> None:
        outputs = {
            "hibernated": (0, "Volume is hibernated (Windows fast startup)", ""),
            "dirty": (0, "Volume flags: DIRTY", ""),
            "clean": (0, "Volume flags: clean", ""),
            "missing": (127, "", "ntfsinfo: command not found"),
            "error": (1, "", "Failed to read volume"),
        }
        sequence = iter(outputs.values())
        runner = FakeRunner(lambda args: next(sequence))
        checker = UnsafeFilesystemChecker(runner)
        hibernated = checker.check("/dev/sda1", "ntfs")
        self.assertFalse(hibernated.safe_for_write)
        self.assertEqual(hibernated.state, "hibernated")
        self.assertTrue(hibernated.issues)
        dirty = checker.check("/dev/sda1", "ntfs3")
        self.assertFalse(dirty.safe_for_write)
        self.assertEqual(dirty.state, "dirty")
        clean = checker.check("/dev/sda1", "ntfs")
        self.assertTrue(clean.safe_for_write)
        self.assertEqual(clean.state, "safe")
        missing = checker.check("/dev/sda1", "ntfs")
        self.assertFalse(missing.safe_for_write)
        self.assertEqual(missing.state, "unknown")
        self.assertIn("unavailable", missing.issues[0])
        error = checker.check("/dev/sda1", "ntfs")
        self.assertFalse(error.safe_for_write)
        self.assertEqual(error.state, "unknown")
        self.assertEqual(runner.calls[0], ["ntfsinfo", "-m", "/dev/sda1"])

        ext4 = checker.check("/dev/sdc1", "ext4")
        self.assertTrue(ext4.safe_for_write)
        squash = checker.check("/dev/sdd1", "squashfs")
        self.assertFalse(squash.safe_for_write)
        self.assertEqual(squash.state, "read_only")
        unsupported = checker.check("/dev/sdd1", "zfs")
        self.assertFalse(unsupported.safe_for_write)
        self.assertEqual(unsupported.state, "unsupported")
        unknown = checker.check("/dev/sdd1", "")
        self.assertFalse(unknown.safe_for_write)
        self.assertEqual(unknown.state, "unknown")

    def test_workspace_permission_falls_back_to_read_only_for_hibernated_ntfs(self) -> None:
        def handler(args: list[str]):
            if args and args[0] == "ntfsinfo":
                return (0, "Volume is hibernated", "")
            if args and args[0] == "mount":
                return (0, "", "")
            return (0, "", "")

        service, op_runner, _ = self.make_service(host_disk_devices(fstype="ntfs", label="WINDOWS"), op_handler=handler)
        service.grant_workspace("/dev/sda1", confirm=True, phrase=WORKSPACE_PHRASE)
        plan = service.plan_mount("/dev/sda1")
        self.assertTrue(plan["decision"]["allowed"])
        self.assertEqual(plan["decision"]["mode"], "ro")
        self.assertFalse(plan["decision"]["requires_workspace"])
        self.assertEqual(plan["filesystem_safety"]["state"], "hibernated")
        self.assertIn("hibernated", plan["decision"]["reason"].lower())
        mount_dir = tmp_mount_dir(self.root)
        result = service.mount_partition("/dev/sda1", mount_dir, confirm=True)
        self.assertEqual(result["mode"], "ro")
        mount_call = [c for c in op_runner.calls if c[0] == "mount"][0]
        self.assertIn("ro", mount_call[2].split(","))
        self.assertNotIn("rw", mount_call[2].split(","))

    def test_unsupported_or_missing_filesystem_is_denied(self) -> None:
        devices = host_disk_devices(fstype="zfs", label="POOL")
        service, op_runner, _ = self.make_service(devices)
        service.grant_safe_read("/dev/sda1", confirm=True)
        plan = service.plan_mount("/dev/sda1")
        self.assertFalse(plan["decision"]["allowed"])
        self.assertIn("not supported", plan["decision"]["reason"])
        with self.assertRaises(PermissionDenied):
            service.mount_partition("/dev/sda1", self.root, confirm=True)

    def test_clean_ntfs_with_explicit_workspace_permission_is_writable_policy(self) -> None:
        service, _, _ = self.make_service(host_disk_devices(fstype="ntfs", label="DATA"))
        service.grant_workspace("/dev/sda1", confirm=True, phrase=WORKSPACE_PHRASE)
        plan = service.plan_mount("/dev/sda1")
        self.assertTrue(plan["decision"]["allowed"])
        self.assertEqual(plan["decision"]["mode"], "rw")
        self.assertTrue(plan["decision"]["requires_workspace"])


class WorkspacePermissionTests(ServiceHarness):
    def test_scenario_7_workspace_requires_explicit_permission_and_phrase(self) -> None:
        state_file = self.root / "state" / "permissions.json"
        mount_root = tmp_mount_dir(self.root, "host_mount")
        devices = host_disk_devices(fstype="ext4", label="DATA", mounted=True, mountpoint=str(mount_root))
        service, op_runner, _ = self.make_service(devices, state_file=state_file)
        snap = service.get_snapshot()
        self.assertEqual(snap.host_permission.mode, HostAccessMode.USB_ONLY)

        # Default USB Only Mode: no permission, no directories.
        with self.assertRaises(PermissionDenied):
            service.create_workspace("/dev/sda1", mount_root, confirm=True, phrase=WORKSPACE_PHRASE)
        self.assertFalse((mount_root / "KACS").exists())
        self.assertEqual(op_runner.calls, [])

        # Granting workspace requires both --confirm and the exact phrase.
        with self.assertRaises(ConfirmationRequired):
            service.grant_workspace("/dev/sda1", confirm=False, phrase=WORKSPACE_PHRASE)
        with self.assertRaises(ConfirmationRequired):
            service.grant_workspace("/dev/sda1", confirm=True, phrase="yes")
        with self.assertRaises(ConfirmationRequired):
            service.grant_workspace("/dev/sda1", confirm=True, phrase=None)
        self.assertFalse(state_file.exists())
        self.assertFalse((mount_root / "KACS").exists())

        permission = service.grant_workspace("/dev/sda1", confirm=True, phrase=WORKSPACE_PHRASE, note="host data")
        self.assertEqual(permission.mode, HostAccessMode.WORKSPACE)
        self.assertTrue(permission.host_write_allowed)
        self.assertEqual(permission.device_paths, ["/dev/sda1"])
        self.assertTrue(state_file.exists())
        loaded = HostAccessManager(state_file).load()
        self.assertEqual(loaded.mode, HostAccessMode.WORKSPACE)
        self.assertTrue(loaded.allows("/dev/sda1"))
        self.assertFalse((mount_root / "KACS").exists(), "granting permission must not create directories silently")

        plan = service.plan_mount("/dev/sda1")
        self.assertTrue(plan["decision"]["allowed"])
        self.assertEqual(plan["decision"]["mode"], "rw")
        self.assertTrue(plan["decision"]["requires_workspace"])
        self.assertEqual(plan["decision"]["options"], ["rw", "nosuid", "nodev"])

        # Workspace creation requires separate confirmation + exact phrase.
        with self.assertRaises(ConfirmationRequired):
            service.create_workspace("/dev/sda1", mount_root, confirm=False, phrase=WORKSPACE_PHRASE)
        with self.assertRaises(ConfirmationRequired):
            service.create_workspace("/dev/sda1", mount_root, confirm=True, phrase="ENABLE")
        with self.assertRaises(ConfirmationRequired):
            service.create_workspace("/dev/sda1", mount_root, confirm=True, phrase=None)
        self.assertFalse((mount_root / "KACS").exists())

        created = service.create_workspace("/dev/sda1", mount_root, confirm=True, phrase=WORKSPACE_PHRASE)
        self.assertEqual(created["root"], str(mount_root / "KACS"))
        expected = {str(mount_root / "KACS" / name) for name in WORKSPACE_DIRS}
        self.assertEqual(set(created["created"]) - {created["root"]}, expected)
        self.assertNotIn(created["root"], created["existed"])
        for name in WORKSPACE_DIRS:
            self.assertTrue((mount_root / "KACS" / name).is_dir(), name)
        self.assertEqual(
            set(WORKSPACE_DIRS),
            {"Applications", "Models", "Projects", "Cache", "Downloads", "UserData"},
        )
        # Nothing outside <mount>/KACS was created.
        self.assertFalse((self.root / "KACS").exists())
        self.assertEqual([p.name for p in mount_root.iterdir()], ["KACS"])

        again = service.create_workspace("/dev/sda1", mount_root, confirm=True, phrase=WORKSPACE_PHRASE)
        self.assertEqual(again["created"], [])
        self.assertEqual(len(again["existed"]), 1 + len(WORKSPACE_DIRS))

        # Paths are confined to <mount>/KACS.
        target = Path(service.validate_workspace_relative_path(mount_root, "Projects/demo/app.py")).resolve()
        self.assertTrue(target.is_relative_to((mount_root / "KACS").resolve()))
        for bad in ("../etc", "/etc/passwd", "Projects/../../escape", str(self.root.parent), "\\Windows"):
            with self.subTest(path=bad):
                with self.assertRaises(PermissionDenied):
                    service.validate_workspace_relative_path(mount_root, bad)

    def test_workspace_creation_rejects_wrong_permission_device_and_unsafe_filesystems(self) -> None:
        mount_root = tmp_mount_dir(self.root, "host_mount")
        devices = host_disk_devices(fstype="ext4", label="DATA", mounted=True, mountpoint=str(mount_root))
        service, _, _ = self.make_service(devices)
        service.grant_safe_read("/dev/sda1", confirm=True)
        with self.assertRaises(PermissionDenied):
            service.create_workspace("/dev/sda1", mount_root, confirm=True, phrase=WORKSPACE_PHRASE)
        self.assertFalse((mount_root / "KACS").exists())

        def dirty_ntfs(args: list[str]):
            if args and args[0] == "ntfsinfo":
                return (0, "Volume is hibernated", "")
            return (0, "", "")

        ntfs_service, _, _ = self.make_service(
            host_disk_devices(fstype="ntfs", label="WINDOWS", mounted=True, mountpoint=str(mount_root)),
            op_handler=dirty_ntfs,
        )
        ntfs_service.grant_workspace("/dev/sda1", confirm=True, phrase=WORKSPACE_PHRASE)
        with self.assertRaises(PermissionDenied):
            ntfs_service.create_workspace("/dev/sda1", mount_root, confirm=True, phrase=WORKSPACE_PHRASE)
        self.assertFalse((mount_root / "KACS").exists())

        # Direct API guard: unsafe filesystem state raises UnsafeFilesystemError.
        with self.assertRaises(UnsafeFilesystemError):
            create_workspace(
                mount_root,
                device_path="/dev/sda1",
                permission=HostPermission(mode=HostAccessMode.WORKSPACE, device_paths=["/dev/sda1"]),
                fs_safety=FilesystemSafety(False, "hibernated", ["NTFS volume appears hibernated"]),
                confirm=True,
                phrase=WORKSPACE_PHRASE,
            )
        self.assertFalse((mount_root / "KACS").exists())

    def test_workspace_rejects_symlink_escape_without_partial_creation(self) -> None:
        mount_root = tmp_mount_dir(self.root, "host_mount")
        workspace = mount_root / "KACS"
        workspace.mkdir()
        outside = self.root / "outside"
        outside.mkdir()
        try:
            (workspace / "Projects").symlink_to(outside, target_is_directory=True)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"symlink creation not permitted on this host: {exc}")
        with self.assertRaises(PermissionDenied):
            create_workspace(
                mount_root,
                device_path="/dev/sda1",
                permission=HostPermission(mode=HostAccessMode.WORKSPACE, device_paths=["/dev/sda1"]),
                fs_safety=FilesystemSafety(True, "safe", []),
                confirm=True,
                phrase=WORKSPACE_PHRASE,
            )
        # Preflight prevented partial directory creation before the symlink conflict.
        self.assertFalse((workspace / "Applications").exists())
        self.assertEqual(list(outside.iterdir()), [])

        # Existing KACS path itself as symlink is also rejected.
        bad_mount = tmp_mount_dir(self.root, "bad_mount")
        (bad_mount / "KACS").symlink_to(outside, target_is_directory=True)
        with self.assertRaises(PermissionDenied):
            create_workspace(
                bad_mount,
                device_path="/dev/sda1",
                permission=HostPermission(mode=HostAccessMode.WORKSPACE, device_paths=["/dev/sda1"]),
                fs_safety=FilesystemSafety(True, "safe", []),
                confirm=True,
                phrase=WORKSPACE_PHRASE,
            )
        self.assertEqual(list(outside.iterdir()), [])


class DisconnectionTests(ServiceHarness):
    def test_scenario_8_unmount_failure_during_safe_remove_is_reported(self) -> None:
        def handler(args: list[str]):
            if args[0] == "umount":
                return (32, "", "umount: /media/usb: not mounted (device disconnected)")
            if args[0] == "sync":
                return (0, "", "")
            return (0, "", "")

        service, op_runner, _ = self.make_service(external_usb_devices(mounted=True, mountpoint="/media/usb"), op_handler=handler)
        with self.assertRaises(ConfirmationRequired):
            service.safe_remove("/dev/sdc", confirm=False)
        self.assertEqual(op_runner.calls, [])
        result = service.safe_remove("/dev/sdc", confirm=True)
        self.assertFalse(result.success)
        self.assertEqual(result.unmounted, [])
        self.assertFalse(result.synced)
        self.assertTrue(any("not mounted" in m for m in result.messages))
        self.assertNotIn(["sync"], op_runner.calls)

    def test_scenario_8_safe_remove_success_order_and_sync(self) -> None:
        service, op_runner, _ = self.make_service(external_usb_devices(mounted=True, mountpoint="/media/usb"))
        result = service.safe_remove("/dev/sdc", confirm=True)
        self.assertTrue(result.success)
        self.assertEqual(result.unmounted, ["/media/usb"])
        self.assertTrue(result.synced)
        self.assertEqual(op_runner.calls, [["umount", "/media/usb"], ["sync"]])

    def test_mount_disconnect_failure_is_graceful(self) -> None:
        def handler(args: list[str]):
            if args[0] == "mount":
                return (1, "", "mount: /dev/sdc1: special device does not exist")
            return (0, "", "")

        service, op_runner, _ = self.make_service(external_usb_devices(mounted=False), op_handler=handler)
        mount_dir = tmp_mount_dir(self.root)
        with self.assertRaises(OperationFailed) as ctx:
            service.mount_partition("/dev/sdc1", mount_dir, confirm=True)
        self.assertIn("Mount failed", str(ctx.exception))
        self.assertEqual(op_runner.calls[0][0], "mount")

    def test_refresh_after_disconnect_does_not_crash(self) -> None:
        service, _, _ = self.make_service(external_usb_devices(mounted=False))
        self.assertEqual(len(service.get_snapshot().devices), 1)
        service.detector, _ = make_detector([], cmdline="", mounts="")
        service.refresh()
        self.assertEqual(service.get_snapshot().devices, [])
        with self.assertRaises(Exception) as ctx:
            service.safe_remove("/dev/sdc", confirm=True)
        self.assertIn("not found", str(ctx.exception).lower())

    def test_fsck_on_disconnected_device_reports_failure_without_repair(self) -> None:
        def handler(args: list[str]):
            if args[0] == "fsck":
                return (4, "", "fsck: /dev/sdc1: No such file or directory")
            return (0, "", "")

        service, op_runner, _ = self.make_service(external_usb_devices(mounted=False), op_handler=handler)
        with self.assertRaises(ConfirmationRequired):
            service.filesystem_check("/dev/sdc1", confirm=False)
        self.assertEqual(op_runner.calls, [])
        with self.assertRaises(OperationFailed) as ctx:
            service.filesystem_check("/dev/sdc1", confirm=True)
        self.assertIn("Read-only check only", str(ctx.exception))
        self.assertEqual(op_runner.calls, [["fsck", "-n", "/dev/sdc1"]])


class SafetyAndDestructiveProtectionTests(ServiceHarness):
    def test_scenario_10_destructive_operations_are_blocked(self) -> None:
        operations = StorageOperations(FakeRunner(default_ops))
        for action in (
            "format",
            "resize_partition",
            "create_partition",
            "delete_partition",
            "overwrite_disk",
            "modify_bootloader",
            "erase_disk",
        ):
            with self.subTest(action=action):
                with self.assertRaises(DestructiveOperationBlocked) as ctx:
                    getattr(operations.guard, action)("/dev/sdb")
                self.assertEqual(ctx.exception.code, "STORAGE_DESTRUCTIVE_OPERATION_BLOCKED")
                self.assertIn("STEP 04", str(ctx.exception))
        self.assertEqual(operations.runner.calls, [])

    def test_mount_unmount_confirmation_and_protected_paths(self) -> None:
        service, op_runner, _ = self.make_service(
            installed_disk_devices(),
            cmdline="BOOT_IMAGE=/boot/vmlinuz root=/dev/sda2 ro quiet",
            mounts="/dev/sda2 / ext4 rw 0 0\n",
        )
        with self.assertRaises(PermissionDenied):
            service.unmount("/", confirm=False)
        with self.assertRaises(PermissionDenied):
            service.unmount("/", confirm=True)
        with self.assertRaises(PermissionDenied):
            service.unmount("/boot/efi", confirm=True)
        self.assertEqual(op_runner.calls, [])

        mounted = self.make_service(external_usb_devices(mounted=True, mountpoint="/media/usb"))[0]
        with self.assertRaises(ConfirmationRequired):
            mounted.unmount("/media/usb", confirm=False)
        never_mounted = self.make_service(external_usb_devices(mounted=False))[0]
        with self.assertRaises(OperationFailed):
            never_mounted.unmount("/media/usb", confirm=True)

        operations = StorageOperations(FakeRunner(default_ops))
        for protected in ("/", "/proc", "/sys", "/dev", "/boot", "/run"):
            with self.subTest(path=protected):
                with self.assertRaises((PermissionDenied, ConfirmationRequired)):
                    operations.unmount(protected, confirm=False)
                with self.assertRaises(PermissionDenied):
                    operations.unmount(protected, confirm=True)
        self.assertEqual(operations.runner.calls, [])

        # Mount never creates a missing mount point.
        mount_dir = self.root / "missing_mount"
        host_service, host_runner, _ = self.make_service(host_disk_devices(fstype="ext4", label="DATA"))
        host_service.grant_safe_read("/dev/sda1", confirm=True)
        with self.assertRaises(OperationFailed) as ctx:
            host_service.mount_partition("/dev/sda1", mount_dir, confirm=True)
        self.assertIn("does not exist", str(ctx.exception))
        self.assertFalse(mount_dir.exists())
        self.assertEqual(host_runner.calls, [])

    def test_fsck_only_read_only_and_rejects_mounted_or_running_filesystems(self) -> None:
        mounted = self.make_service(host_disk_devices(fstype="ext4", label="DATA", mounted=True, mountpoint="/media/host"))[0]
        mounted.grant_safe_read("/dev/sda1", confirm=True)
        with self.assertRaises(OperationFailed) as ctx:
            mounted.filesystem_check("/dev/sda1", confirm=True)
        self.assertIn("mounted", str(ctx.exception).lower())

        live, live_runner, _ = self.make_service(live_usb_devices(), cmdline=LIVE_CMDLINE_TEMP, mounts=LIVE_MOUNTS)
        with self.assertRaises(LiveMediumProtected):
            live.filesystem_check("/dev/sdb1", confirm=True)
        self.assertEqual(live_runner.calls, [])

        clean_service, clean_runner, _ = self.make_service(external_usb_devices(mounted=False))
        result = clean_service.filesystem_check("/dev/sdc1", confirm=True)
        self.assertTrue(result["read_only_check"])
        self.assertEqual(result["returncode"], 0)
        self.assertEqual(clean_runner.calls, [["fsck", "-n", "/dev/sdc1"]])
        self.assertNotIn("-y", clean_runner.calls[0])
        self.assertNotIn("-a", clean_runner.calls[0])

    def test_smart_health_parsing_and_unknown_fallbacks(self) -> None:
        def make_health(handler) -> tuple[object, FakeRunner]:
            service, runner, _ = self.make_service(host_disk_devices(), op_handler=handler)
            return service, runner

        ok_handler = lambda args: (0, json.dumps({
            "device": {"name": "/dev/sda"},
            "smart_status": {"passed": True},
            "temperature": {"current": 34},
            "power_on_time": {"hours": 1200},
            "model_name": "Test SSD",
        }), "")
        service, _ = make_health(ok_handler)
        health = service.storage_health("/dev/sda")
        self.assertEqual(health.status, "ok")
        self.assertEqual(health.details["temperature_c"], 34)
        self.assertEqual(health.details["power_on_hours"], 1200)

        fail_handler = lambda args: (0, json.dumps({"smart_status": {"passed": False}}), "")
        service, _ = make_health(fail_handler)
        self.assertEqual(service.storage_health("/dev/sda").status, "failing")

        service, _ = make_health(lambda args: (127, "", "smartctl: command not found"))
        health = service.storage_health("/dev/sda")
        self.assertEqual(health.status, "unknown")
        self.assertIn("unavailable", health.summary)

        service, _ = make_health(lambda args: (0, "not json", ""))
        health = service.storage_health("/dev/sda")
        self.assertEqual(health.status, "unknown")
        self.assertIn("could not be parsed", health.summary)

    def test_running_live_medium_path_matching(self) -> None:
        self.assertTrue(targets_running_medium("/dev/sdb1", "/dev/sdb1"))
        self.assertTrue(targets_running_medium("/dev/sdb", "/dev/sdb1"))
        self.assertTrue(targets_running_medium("/dev/nvme0n1", "/dev/nvme0n1p1"))
        self.assertTrue(targets_running_medium("/run/live/medium", "/run/live/medium/rootfs"))
        self.assertTrue(targets_running_medium("/run/live/medium", "/run/live/medium"))
        self.assertFalse(targets_running_medium("/dev/sda", "/dev/sdb1"))
        self.assertFalse(targets_running_medium("/dev/sda1", "/dev/sdb1"))
        self.assertFalse(targets_running_medium("/dev/sdb2", "/dev/sdb1"))


class CliUiTests(ServiceHarness):
    def run_cli(self, argv: list[str], service: StorageService) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(argv, service=service)
        return code, out.getvalue(), err.getvalue()

    def test_cli_status_text_and_json_show_storage_interface(self) -> None:
        service, _, _ = self.make_service(
            live_usb_devices(),
            cmdline=LIVE_CMDLINE_TEMP,
            mounts=LIVE_MOUNTS,
        )
        code, out, err = self.run_cli(["--json", "status"], service)
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["data"]["mode"], "live_temporary")
        self.assertEqual(payload["data"]["devices"][0]["kind"], "live_usb")
        self.assertEqual(payload["data"]["host_permission"]["mode"], "usb_only")
        self.assertEqual(err, "")

        code, out, err = self.run_cli(["status"], service)
        self.assertEqual(code, 0)
        self.assertIn("KACS OS", out)
        self.assertIn("LIVE USB - TEMPORARY SESSION", out)
        self.assertIn("USB Only Mode", out)
        self.assertIn("Live USB", out)
        self.assertIn("/dev/sdb1", out)
        self.assertIn("mounted /run/live/medium", out)
        self.assertEqual(err, "")

    def test_cli_mount_requires_confirm_and_respects_policy(self) -> None:
        service, op_runner, _ = self.make_service(external_usb_devices(mounted=False))
        mount_dir = tmp_mount_dir(self.root)
        code, out, err = self.run_cli(["--json", "mount", "/dev/sdc1", str(mount_dir)], service)
        self.assertEqual(code, 2)
        payload = json.loads(out)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error"]["code"], "STORAGE_CONFIRMATION_REQUIRED")
        self.assertEqual(op_runner.calls, [])

        code, out, _ = self.run_cli(["--json", "mount", "/dev/sdc1", str(mount_dir), "--confirm"], service)
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["data"]["mode"], "ro")
        self.assertEqual(payload["data"]["options"], ["ro", "nosuid", "nodev", "noexec"])
        self.assertEqual(op_runner.calls[0][:3], ["mount", "-o", "ro,nosuid,nodev,noexec"])

    def test_cli_host_access_and_workspace_flow(self) -> None:
        state_file = self.root / "state" / "permissions.json"
        mount_root = tmp_mount_dir(self.root, "host_mount")
        devices = host_disk_devices(fstype="ext4", label="DATA", mounted=True, mountpoint=str(mount_root))
        service, _, _ = self.make_service(devices, state_file=state_file)

        code, out, _ = self.run_cli(["--json", "mount-plan", "/dev/sda1"], service)
        self.assertEqual(code, 0)
        self.assertFalse(json.loads(out)["data"]["decision"]["allowed"])

        code, out, _ = self.run_cli(["--json", "host-access", "safe-read", "/dev/sda1"], service)
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out)["error"]["code"], "STORAGE_CONFIRMATION_REQUIRED")
        self.assertFalse(state_file.exists())

        code, out, _ = self.run_cli(["--json", "host-access", "safe-read", "/dev/sda1", "--confirm"], service)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["data"]["mode"], "safe_read")

        code, out, _ = self.run_cli(["--json", "host-access", "workspace", "/dev/sda1", "--confirm", "--phrase", "wrong"], service)
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out)["error"]["code"], "STORAGE_CONFIRMATION_REQUIRED")

        code, out, _ = self.run_cli(
            ["--json", "host-access", "workspace", "/dev/sda1", "--confirm", "--phrase", WORKSPACE_PHRASE], service
        )
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["data"]["mode"], "workspace")
        self.assertFalse((mount_root / "KACS").exists())

        code, out, _ = self.run_cli(
            ["--json", "workspace-create", "/dev/sda1", str(mount_root), "--confirm", "--phrase", WORKSPACE_PHRASE],
            service,
        )
        self.assertEqual(code, 0)
        data = json.loads(out)["data"]
        self.assertEqual(len(data["created"]), 7)
        self.assertTrue((mount_root / "KACS" / "Models").is_dir())

        code, out, _ = self.run_cli(["--json", "permissions"], service)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["data"]["mode"], "workspace")

        code, out, _ = self.run_cli(["--json", "host-access", "revoke", "--confirm"], service)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["data"]["mode"], "usb_only")

    def test_cli_capacity_installer_errors_and_destructive_refusal(self) -> None:
        service, _, _ = self.make_service(
            live_usb_devices(),
            cmdline=LIVE_CMDLINE_TEMP,
            mounts=LIVE_MOUNTS,
        )
        code, out, _ = self.run_cli(["--json", "capacity-check", "--capacity", "32G"], service)
        self.assertEqual(code, 0)
        data = json.loads(out)["data"]
        self.assertFalse(data["valid"])
        self.assertTrue(any("ADR-018" in reason for reason in data["reasons"]))

        code, out, _ = self.run_cli(["--json", "capacity-check", "--capacity", "64G"], service)
        self.assertEqual(code, 0)
        self.assertTrue(json.loads(out)["data"]["valid"])

        code, out, _ = self.run_cli(["capacity-check", "--capacity", "64G"], service)
        self.assertEqual(code, 0)
        self.assertIn("VALID", out)

        code, out, _ = self.run_cli(["--json", "install-targets", "--uefi"], service)
        self.assertEqual(code, 0)
        payload = json.loads(out)["data"]
        self.assertEqual(payload["summary"]["protected_live_media"], ["/dev/sdb"])
        self.assertTrue(payload["targets"][0]["is_running_live_usb"])
        self.assertFalse(payload["targets"][0]["eligible_for_installer"])
        self.assertEqual(payload["targets"][0]["bootloader_mode"], "uefi")

        code, out, _ = self.run_cli(["--json", "device", "/dev/does-not-exist"], service)
        self.assertEqual(code, 1)
        self.assertFalse(json.loads(out)["ok"])
        self.assertIn("not found", json.loads(out)["error"]["message"].lower())

        code, out, err = self.run_cli(["--json", "mount", "/dev/sdb1", str(self.root), "--confirm"], service)
        self.assertEqual(code, 2)
        payload = json.loads(out)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error"]["code"], "STORAGE_LIVE_MEDIUM_PROTECTED")

        # No destructive subcommand exists in the CLI parser.
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as ctx:
            cli.main(["format", "/dev/sdb"], service=service)
        self.assertEqual(ctx.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
