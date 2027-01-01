"""STEP 03 scenarios 1-5: live USB modes, persistence recovery (simulated), full install."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from storage.kacs_storage import (
    DeviceKind,
    PersistenceLayoutConfig,
    PersistenceStatus,
    StorageMode,
    discover_install_targets,
    parse_persistence_conf,
    render_persistence_conf,
    summarize_targets,
    validate_persistence_partition,
)
from storage.kacs_storage.models import Partition

from .support import (
    LIVE_CMDLINE_PERSIST,
    LIVE_CMDLINE_PERSIST_ENC,
    LIVE_CMDLINE_TEMP,
    LIVE_MOUNTS,
    PERSISTENCE_CONF,
    host_disk_devices,
    installed_disk_devices,
    live_usb_devices,
    make_detector,
)


class LiveUsbTests(unittest.TestCase):
    def test_scenario_1_live_usb_without_persistence(self) -> None:
        detector, runner = make_detector(
            live_usb_devices(),
            cmdline=LIVE_CMDLINE_TEMP,
            mounts=LIVE_MOUNTS,
        )
        snap = detector.detect()
        self.assertEqual(snap.mode, StorageMode.LIVE_TEMPORARY)
        self.assertEqual(snap.root_fstype, "overlay")
        self.assertEqual(snap.running_medium_path, "/dev/sdb1")
        self.assertEqual(len(snap.devices), 1)
        device = snap.devices[0]
        self.assertEqual(device.kind, DeviceKind.LIVE_USB)
        self.assertEqual(device.transport, "usb")
        self.assertEqual(device.path, "/dev/sdb")
        live_part = snap.find_partition("/dev/sdb1")
        self.assertIsNotNone(live_part)
        assert live_part is not None
        self.assertTrue(live_part.is_running_medium)
        self.assertFalse(live_part.is_host_storage)
        self.assertFalse(live_part.is_persistence)
        self.assertEqual(snap.persistence.status, PersistenceStatus.NOT_CONFIGURED)
        self.assertFalse(snap.persistence.requested)
        self.assertFalse(snap.persistence.active)
        self.assertIn("temporary", snap.persistence.message.lower())
        self.assertFalse(snap.host_permission.host_access_granted)
        self.assertEqual(snap.host_permission.mode.value, "usb_only")
        self.assertEqual(runner.calls[0][0], "lsblk")
        self.assertIn("MOUNTPOINTS", runner.calls[0][-1])

    def test_scenario_2_live_usb_with_persistence(self) -> None:
        detector, _ = make_detector(
            live_usb_devices(with_persistence=True),
            cmdline=LIVE_CMDLINE_PERSIST,
            mounts=LIVE_MOUNTS,
            conf_texts={"/mnt/persistence/persistence.conf": PERSISTENCE_CONF},
        )
        snap = detector.detect()
        self.assertEqual(snap.mode, StorageMode.LIVE_PERSISTENT)
        self.assertEqual(snap.devices[0].kind, DeviceKind.PERSISTENT_USB)
        self.assertTrue(snap.persistence.requested)
        self.assertTrue(snap.persistence.active)
        self.assertEqual(snap.persistence.status, PersistenceStatus.AVAILABLE)
        self.assertEqual(snap.persistence.partition_path, "/dev/sdb3")
        self.assertEqual(snap.persistence.label, "persistence")
        self.assertIn("/etc/NetworkManager/system-connections", snap.persistence.paths)
        self.assertIn("/etc/kacs", snap.persistence.paths)
        self.assertFalse(snap.persistence.encrypted)
        part = snap.find_partition("/dev/sdb3")
        assert part is not None
        self.assertTrue(part.is_persistence)

    def test_live_usb_persistence_partition_detected_but_not_requested(self) -> None:
        detector, _ = make_detector(
            live_usb_devices(with_persistence=True),
            cmdline=LIVE_CMDLINE_TEMP,
            mounts=LIVE_MOUNTS,
            conf_texts={"/mnt/persistence/persistence.conf": PERSISTENCE_CONF},
        )
        snap = detector.detect()
        self.assertEqual(snap.mode, StorageMode.LIVE_TEMPORARY)
        self.assertEqual(snap.devices[0].kind, DeviceKind.PERSISTENT_USB)
        self.assertEqual(snap.persistence.status, PersistenceStatus.AVAILABLE)
        self.assertFalse(snap.persistence.active)
        self.assertFalse(snap.persistence.requested)
        self.assertIn("not enabled", snap.persistence.message.lower())

    def test_encrypted_persistence_locked_falls_back_to_temporary(self) -> None:
        detector, _ = make_detector(
            live_usb_devices(with_persistence=True, encrypted=True),
            cmdline=LIVE_CMDLINE_PERSIST_ENC,
            mounts=LIVE_MOUNTS,
        )
        snap = detector.detect()
        self.assertEqual(snap.persistence.status, PersistenceStatus.ENCRYPTED_LOCKED)
        self.assertTrue(snap.persistence.encrypted)
        self.assertTrue(snap.persistence.unlock_required)
        self.assertFalse(snap.persistence.active)
        self.assertEqual(snap.mode, StorageMode.LIVE_TEMPORARY)
        self.assertTrue(any("temporary" in w.lower() for w in snap.warnings))
        self.assertTrue(any("encrypted" in w.lower() for w in snap.warnings))

    def test_live_boot_without_identifiable_medium_warns(self) -> None:
        devices = [host_disk_devices()[0]]
        detector, _ = make_detector(devices, cmdline=LIVE_CMDLINE_TEMP, mounts=LIVE_MOUNTS)
        snap = detector.detect()
        self.assertEqual(snap.mode, StorageMode.LIVE_TEMPORARY)
        self.assertEqual(snap.running_medium_path, "")
        self.assertTrue(any("could not be identified" in w for w in snap.warnings))


class PersistenceRecoverySimulationTests(unittest.TestCase):
    """Scenario 3: persistence availability/recovery logic across simulated boots.

    These are detection/policy simulations with injected fixtures, NOT an actual
    reboot of a built ISO (STEP 03 forbids ISO builds and no VM boot was run).
    """

    def test_scenario_3_simulated_reboot_restores_persistence(self) -> None:
        conf = {"/mnt/persistence/persistence.conf": PERSISTENCE_CONF}
        devices = live_usb_devices(with_persistence=True)
        boot_one, _ = make_detector(devices, cmdline=LIVE_CMDLINE_PERSIST, mounts=LIVE_MOUNTS, conf_texts=conf)
        snap_one = boot_one.detect()
        self.assertEqual(snap_one.mode, StorageMode.LIVE_PERSISTENT)
        self.assertTrue(snap_one.persistence.active)

        # Simulated reboot: fixed persistence partition is detected again.
        boot_two, _ = make_detector(devices, cmdline=LIVE_CMDLINE_PERSIST, mounts=LIVE_MOUNTS, conf_texts=conf)
        snap_two = boot_two.detect()
        self.assertEqual(snap_two.mode, StorageMode.LIVE_PERSISTENT)
        self.assertTrue(snap_two.persistence.active)
        self.assertEqual(snap_two.persistence.paths, snap_one.persistence.paths)

        # Boot without the persistence token: data intact but not active this boot.
        boot_plain, _ = make_detector(devices, cmdline=LIVE_CMDLINE_TEMP, mounts=LIVE_MOUNTS, conf_texts=conf)
        snap_plain = boot_plain.detect()
        self.assertEqual(snap_plain.mode, StorageMode.LIVE_TEMPORARY)
        self.assertEqual(snap_plain.persistence.status, PersistenceStatus.AVAILABLE)
        self.assertFalse(snap_plain.persistence.active)

    def test_persistence_requested_but_partition_missing_falls_back(self) -> None:
        detector, _ = make_detector(
            live_usb_devices(with_persistence=False),
            cmdline=LIVE_CMDLINE_PERSIST,
            mounts=LIVE_MOUNTS,
        )
        snap = detector.detect()
        self.assertEqual(snap.persistence.status, PersistenceStatus.NOT_CONFIGURED)
        self.assertTrue(snap.persistence.requested)
        self.assertFalse(snap.persistence.active)
        self.assertEqual(snap.mode, StorageMode.LIVE_TEMPORARY)
        self.assertTrue(any("unavailable" in w.lower() for w in snap.warnings))
        self.assertIn("temporary", snap.persistence.message.lower())

    def test_persistence_requested_with_invalid_conf_falls_back(self) -> None:
        detector, _ = make_detector(
            live_usb_devices(with_persistence=True),
            cmdline=LIVE_CMDLINE_PERSIST,
            mounts=LIVE_MOUNTS,
            conf_texts={"/mnt/persistence/persistence.conf": "/home union\n../etc union\n"},
        )
        snap = detector.detect()
        self.assertEqual(snap.persistence.status, PersistenceStatus.INVALID)
        self.assertFalse(snap.persistence.active)
        self.assertEqual(snap.mode, StorageMode.LIVE_TEMPORARY)
        self.assertTrue(any("invalid" in w.lower() for w in snap.warnings))

    def test_persistence_conf_parsing_rules(self) -> None:
        parsed = parse_persistence_conf(render_persistence_conf())
        self.assertTrue(parsed.valid)
        self.assertFalse(parsed.full_root_overlay)
        self.assertIn("/home", parsed.paths)
        self.assertIn("/etc/ssh", parsed.paths)
        self.assertIn("/etc/kacs", parsed.paths)

        bad = parse_persistence_conf("/home union\nrelative/path union\n/etc/../root union\n")
        self.assertFalse(bad.valid)
        self.assertEqual(len(bad.errors), 2)

        root = parse_persistence_conf("/ union\n")
        self.assertTrue(root.valid)
        self.assertTrue(root.full_root_overlay)
        self.assertTrue(root.warnings)

        empty = parse_persistence_conf("# only comments\n")
        self.assertFalse(empty.valid)

        bad_options = parse_persistence_conf("/home bad;option\n")
        self.assertFalse(bad_options.valid)

    def test_persistence_partition_validation_rules(self) -> None:
        encrypted = Partition(name="sdb3", path="/dev/sdb3", fstype="crypto_LUKS", label="persistence")
        info = validate_persistence_partition(encrypted)
        self.assertEqual(info.status, PersistenceStatus.ENCRYPTED_LOCKED)
        self.assertTrue(info.unlock_required)
        self.assertTrue(info.encrypted)

        wrong_label = Partition(name="sdb3", path="/dev/sdb3", fstype="ext4", label="data")
        self.assertEqual(validate_persistence_partition(wrong_label).status, PersistenceStatus.NOT_CONFIGURED)

        wrong_fs = Partition(name="sdb3", path="/dev/sdb3", fstype="vfat", label="persistence")
        self.assertEqual(validate_persistence_partition(wrong_fs).status, PersistenceStatus.INVALID)

        unmounted = Partition(name="sdb3", path="/dev/sdb3", fstype="ext4", label="persistence")
        unmounted.encrypted = False
        info = validate_persistence_partition(unmounted)
        self.assertEqual(info.status, PersistenceStatus.AVAILABLE)
        self.assertIn("not inspected", info.message)

        mounted = Partition(name="sdb3", path="/dev/sdb3", fstype="ext4", label="persistence")
        info = validate_persistence_partition(mounted, conf_text="/home union\n/etc/kacs union\n")
        self.assertEqual(info.status, PersistenceStatus.AVAILABLE)
        self.assertEqual(info.paths, ["/home", "/etc/kacs"])


class FullInstallationTests(unittest.TestCase):
    def test_scenario_4_full_install_on_hdd_ssd(self) -> None:
        detector, _ = make_detector(
            installed_disk_devices(),
            cmdline="BOOT_IMAGE=/boot/vmlinuz-7.2.15+kali-amd64 root=/dev/sda2 ro quiet",
            mounts="/dev/sda2 / ext4 rw,relatime 0 0\n/dev/sda1 /boot/efi vfat rw 0 0\n",
        )
        snap = detector.detect()
        self.assertEqual(snap.mode, StorageMode.INSTALLED)
        self.assertEqual(snap.root_fstype, "ext4")
        self.assertEqual(snap.root_mount, "/dev/sda2")
        self.assertEqual(snap.running_medium_path, "")
        self.assertEqual(len(snap.devices), 1)
        device = snap.devices[0]
        self.assertEqual(device.kind, DeviceKind.INSTALLED_OS_DISK)
        self.assertNotIn(device.kind, {DeviceKind.LIVE_USB, DeviceKind.PERSISTENT_USB})
        root_part = snap.find_partition("/dev/sda2")
        assert root_part is not None
        self.assertTrue(root_part.contains_os)
        self.assertIn("root filesystem mounted at /", root_part.os_evidence)
        self.assertFalse(root_part.is_running_medium)
        self.assertFalse(root_part.is_persistence)
        self.assertEqual(root_part.mountpoint, "/")
        efi = snap.find_partition("/dev/sda1")
        assert efi is not None
        self.assertTrue(efi.contains_os)
        self.assertFalse(snap.persistence.requested)
        self.assertFalse(snap.persistence.active)
        self.assertEqual(snap.persistence.status, PersistenceStatus.NOT_CONFIGURED)
        self.assertNotIn("persistence", snap.boot_cmdline.split())

    def test_scenario_5_full_install_on_usb(self) -> None:
        detector, _ = make_detector(
            installed_disk_devices(usb=True),
            cmdline="BOOT_IMAGE=/boot/vmlinuz-7.2.15+kali-amd64 root=/dev/sdb2 ro quiet",
            mounts="/dev/sdb2 / ext4 rw,relatime 0 0\n/dev/sdb1 /boot/efi vfat rw 0 0\n",
        )
        snap = detector.detect()
        self.assertEqual(snap.mode, StorageMode.INSTALLED)
        self.assertEqual(snap.root_mount, "/dev/sdb2")
        self.assertEqual(snap.root_fstype, "ext4")
        device = snap.devices[0]
        self.assertEqual(device.kind, DeviceKind.INSTALLED_OS_DISK)
        self.assertTrue(device.transport == "usb")
        self.assertEqual(device.kind, DeviceKind.INSTALLED_OS_DISK)
        root_part = snap.find_partition("/dev/sdb2")
        assert root_part is not None
        self.assertTrue(root_part.contains_os)
        self.assertFalse(root_part.is_running_medium)
        self.assertFalse(root_part.is_persistence)
        self.assertFalse(snap.persistence.active)
        self.assertFalse(snap.persistence.requested)
        self.assertEqual(snap.persistence.status, PersistenceStatus.NOT_CONFIGURED)

        # Running installed USB must not be offered as a Step 04 install target.
        targets = discover_install_targets(snap, uefi_boot=True)
        self.assertEqual(len(targets), 1)
        self.assertTrue(targets[0].is_running_system_disk)
        self.assertFalse(targets[0].eligible_for_installer)
        self.assertTrue(any("currently running installed OS" in r for r in targets[0].block_reasons))

    def test_installed_filesystem_is_never_live_persistence_target(self) -> None:
        detector, _ = make_detector(
            installed_disk_devices(),
            cmdline="BOOT_IMAGE=/boot/vmlinuz root=/dev/sda2 ro quiet persistence",
            mounts="/dev/sda2 / ext4 rw 0 0\n/dev/sda1 /boot/efi vfat rw 0 0\n",
        )
        snap = detector.detect()
        self.assertEqual(snap.mode, StorageMode.INSTALLED)
        self.assertFalse(snap.persistence.active)
        self.assertEqual(snap.persistence.partition_path, "")


class InstallerReadinessTests(unittest.TestCase):
    def test_live_medium_is_always_blocked_as_install_target(self) -> None:
        detector, _ = make_detector(
            live_usb_devices(),
            cmdline=LIVE_CMDLINE_TEMP,
            mounts=LIVE_MOUNTS,
        )
        snap = detector.detect()
        targets = discover_install_targets(snap, uefi_boot=True)
        live = [t for t in targets if t.disk_path == "/dev/sdb"][0]
        self.assertTrue(live.is_running_live_usb)
        self.assertFalse(live.eligible_for_installer)
        self.assertTrue(any("Running live USB" in r for r in live.block_reasons))
        self.assertEqual(live.bootloader_mode, "uefi")
        self.assertTrue(live.requires_manual_partitioning)
        summary = summarize_targets(targets)
        self.assertIn("/dev/sdb", summary["protected_live_media"])
        self.assertNotIn("/dev/sdb", summary["eligible"])

    def test_host_and_existing_os_disks_have_installer_metadata(self) -> None:
        devices = host_disk_devices(fstype="ext4", label="DATA") + host_disk_devices()
        # second device duplicates sda; use two distinct disks instead
        devices = [
            host_disk_devices()[0],
            {
                "name": "sdc",
                "path": "/dev/sdc",
                "type": "disk",
                "size": 256_000_000_000,
                "fstype": "",
                "label": "",
                "mountpoints": [],
                "ro": False,
                "rm": False,
                "hotplug": False,
                "model": "Existing OS Disk",
                "tran": "nvme",
                "serial": "X",
                "children": [
                    {"name": "sdc1", "path": "/dev/sdc1", "type": "part", "size": 100_000_000, "fstype": "vfat", "label": "EFI", "partlabel": "EFI System Partition", "mountpoints": []},
                    {"name": "sdc2", "path": "/dev/sdc2", "type": "part", "size": 200_000_000_000, "fstype": "ext4", "label": "Linux", "mountpoints": []},
                ],
            },
        ]
        detector, _ = make_detector(devices, cmdline="", mounts="")
        snap = detector.detect()
        targets = discover_install_targets(snap, uefi_boot=False)
        by_path = {t.disk_path: t for t in targets}
        self.assertTrue(by_path["/dev/sda"].eligible_for_installer)
        self.assertFalse(by_path["/dev/sda"].existing_os_detected)
        self.assertFalse(by_path["/dev/sda"].requires_reformat)  # clean ext4 DATA partition
        self.assertTrue(by_path["/dev/sda"].is_host_storage)
        self.assertEqual(by_path["/dev/sda"].bootloader_mode, "bios")
        self.assertTrue(by_path["/dev/sdc"].existing_os_detected)
        self.assertTrue(by_path["/dev/sdc"].requires_existing_os_confirmation)
        self.assertTrue(by_path["/dev/sdc"].eligible_for_installer)  # Step 04 must confirm explicitly
        self.assertTrue(by_path["/dev/sdc"].existing_os_evidence)

    def test_layout_capacity_validation(self) -> None:
        cfg = PersistenceLayoutConfig()
        self.assertEqual((cfg.main_os_gb, cfg.persistence_gb), (20.0, 8.0))
        self.assertFalse(cfg.validate_capacity(32_000_000_000).valid)
        self.assertTrue(any("ADR-018" in r for r in cfg.validate_capacity(32_000_000_000).reasons))
        self.assertTrue(cfg.validate_capacity(64_000_000_000).valid)
        self.assertFalse(cfg.validate_capacity(0).valid)
        custom = PersistenceLayoutConfig(main_os_gb=10, persistence_gb=5, reserve_gb=2)
        self.assertTrue(custom.validate_capacity(32_000_000_000).valid)
        self.assertFalse(custom.validate_capacity(16_000_000_000).valid)
        # actual smaller "64GB" USB that reports less usable capacity than required
        self.assertFalse(cfg.validate_capacity(39_000_000_000).valid)


if __name__ == "__main__":
    unittest.main()
