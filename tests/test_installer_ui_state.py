"""Unit tests for the pure-Python GTK wizard state (no GTK import required)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kacs_test_helpers import (  # noqa: E402
    ESP_GUID,
    GIB,
    MIB,
    linux_os,
    make_disk,
    make_part,
    os_result,
    windows_os,
)

from kacs_installer.discovery import DiscoveryResult  # noqa: E402
from kacs_installer.errors import InstallerError  # noqa: E402
from kacs_installer.model import (  # noqa: E402
    DiskKind,
    FirmwareMode,
    InstallationMode,
    LiveSource,
    PartitionAction,
    PartitionRole,
    expected_confirmation_phrase,
)
from kacs_installer.ui.state import (  # noqa: E402
    MODE_DESCRIPTIONS,
    MODE_LABELS,
    WizardState,
    human_size,
)
from kacs_installer.validation import validate_config  # noqa: E402


def make_discovery(
    *,
    firmware: FirmwareMode = FirmwareMode.UEFI,
    disks=None,
    live_source: LiveSource | None = None,
    oses=(),
    esps=None,
) -> DiscoveryResult:
    return DiscoveryResult(
        disks=list(disks or []),
        live_source=live_source or LiveSource(),
        os_detection=os_result(*oses, esps=list(esps or [])),
        firmware=firmware,
    )


class ModeAvailabilityTests(unittest.TestCase):
    def setUp(self):
        self.esp = make_part(1, 1 * MIB, 512 * MIB, fstype="vfat", is_esp=True, parttype=ESP_GUID)
        self.win = make_part(2, 513 * MIB, 15 * GIB, fstype="ntfs", label="Windows")
        self.internal = make_disk(path="/dev/sda", name="sda", size_bytes=40 * GIB, partitions=[self.esp, self.win])
        self.live = make_disk(path="/dev/sdc", name="sdc", size_bytes=8 * GIB, kind=DiskKind.USB, live=True)
        self.usb = make_disk(path="/dev/sdd", name="sdd", size_bytes=32 * GIB, kind=DiskKind.USB)
        self.discovery = make_discovery(
            disks=[self.internal, self.live, self.usb],
            live_source=LiveSource(disk_path="/dev/sdc", medium_mount="/run/live/medium"),
            oses=[windows_os(self.win.path)],
            esps=[self.esp],
        )

    def test_no_discovery_disables_every_mode_and_has_no_disks(self):
        st = WizardState()
        for mode in InstallationMode:
            self.assertTrue(st.mode_availability_reason(mode))
            self.assertEqual(st.disks_for_mode(mode), [])
        self.assertFalse(st.rebuild_plan())
        self.assertIn("Select a storage device", st.plan_error)

    def test_erase_lists_only_internal_eligible_disks_not_live_usb(self):
        st = WizardState(discovery=self.discovery)
        self.assertEqual(st.mode_availability_reason(InstallationMode.ERASE_DISK), "")
        self.assertEqual([d.path for d in st.disks_for_mode(InstallationMode.ERASE_DISK)], ["/dev/sda"])
        self.assertEqual([d.path for d in st.disks_for_mode(InstallationMode.MANUAL)], ["/dev/sda"])

    def test_usb_mode_lists_only_separate_usb_and_blocks_live_usb(self):
        st = WizardState(discovery=self.discovery)
        self.assertEqual(st.mode_availability_reason(InstallationMode.USB_INSTALL), "")
        self.assertEqual([d.path for d in st.disks_for_mode(InstallationMode.USB_INSTALL)], ["/dev/sdd"])

    def test_usb_mode_unavailable_with_only_the_live_usb(self):
        discovery = make_discovery(
            disks=[self.internal, self.live],
            live_source=LiveSource(disk_path="/dev/sdc", medium_mount="/run/live/medium"),
        )
        st = WizardState(discovery=discovery)
        self.assertIn("USB", st.mode_availability_reason(InstallationMode.USB_INSTALL))
        self.assertEqual(st.disks_for_mode(InstallationMode.USB_INSTALL), [])

    def test_dual_boot_requires_existing_os_and_keeps_duplicate_os_elsewhere(self):
        st = WizardState(discovery=self.discovery)
        self.assertEqual(st.mode_availability_reason(InstallationMode.DUAL_BOOT), "")
        self.assertEqual([o.name for o in st.oses_for_mode(InstallationMode.DUAL_BOOT)], ["Windows"])
        # Free space excludes alignment/reserved gaps around partitions.
        self.assertAlmostEqual(
            st.free_bytes_on_disk("/dev/sda"),
            40 * GIB - (513 * MIB + 15 * GIB),
            delta=4 * MIB,
        )

        blank = make_disk(path="/dev/sdb", name="sdb", size_bytes=60 * GIB)
        no_os = WizardState(discovery=make_discovery(disks=[blank], oses=[], esps=[]))
        self.assertIn("No installed Windows or Linux", no_os.mode_availability_reason(InstallationMode.DUAL_BOOT))

        # An OS on a disk that is not eligible for dual-boot (the live USB) is ignored.
        st_other = WizardState(
            discovery=make_discovery(
                disks=[blank, self.internal],
                oses=[linux_os("/dev/sda2", disk_path="/dev/sda")],
            )
        )
        self.assertEqual([o.partition_path for o in st_other.oses_for_mode(InstallationMode.DUAL_BOOT)], ["/dev/sda2"])

    def test_mode_labels_and_descriptions_cover_all_modes(self):
        for mode in InstallationMode:
            self.assertIn(mode, MODE_LABELS)
            self.assertIn(mode, MODE_DESCRIPTIONS)
            self.assertTrue(MODE_LABELS[mode])
            self.assertTrue(MODE_DESCRIPTIONS[mode])


class PlanningThroughStateTests(unittest.TestCase):
    def _erase_state(self, firmware=FirmwareMode.UEFI):
        disk = make_disk(path="/dev/sda", name="sda", size_bytes=25 * GIB, kind=DiskKind.NVME, tran="nvme")
        st = WizardState(discovery=make_discovery(firmware=firmware, disks=[disk]))
        st.select_mode(InstallationMode.ERASE_DISK)
        st.select_disk(disk.path)
        return st

    def test_erase_plan_contains_esp_root_and_swap(self):
        st = self._erase_state()
        self.assertTrue(st.plan is not None)
        self.assertEqual(st.plan.disk_path, "/dev/sda")
        self.assertTrue(st.plan.wipe_disk)
        roles = {e.role for e in st.plan.entries}
        self.assertEqual(roles, {PartitionRole.ESP, PartitionRole.ROOT, PartitionRole.SWAP})
        self.assertTrue(all(e.action == PartitionAction.CREATE for e in st.plan.entries))

        st.layout.separate_home = True
        st.layout.swap_bytes = 0
        self.assertTrue(st.rebuild_plan())
        roles = {e.role for e in st.plan.entries}
        # swap_bytes == 0 means "no swap partition".
        self.assertEqual(roles, {PartitionRole.ESP, PartitionRole.ROOT, PartitionRole.HOME})
        self.assertTrue(all(e.action == PartitionAction.CREATE for e in st.plan.entries))

    def test_erase_bios_plan_includes_bios_grub_on_gpt(self):
        st = self._erase_state(firmware=FirmwareMode.BIOS)
        self.assertIsNotNone(st.plan)
        roles = {e.role for e in st.plan.entries}
        self.assertIn(PartitionRole.BIOS_GRUB, roles)
        self.assertNotIn(PartitionRole.ESP, roles)

    def test_usb_install_plan_targets_usb_disk(self):
        usb = make_disk(path="/dev/sdb", name="sdb", size_bytes=32 * GIB, kind=DiskKind.USB)
        live = make_disk(path="/dev/sdc", name="sdc", size_bytes=8 * GIB, kind=DiskKind.USB, live=True)
        st = WizardState(
            discovery=make_discovery(
                disks=[usb, live],
                live_source=LiveSource(disk_path="/dev/sdc", medium_mount="/run/live/medium"),
            )
        )
        st.select_mode(InstallationMode.USB_INSTALL)
        self.assertIsNone(st.disk_path)  # mode change clears previous selection
        st.select_disk(usb.path)
        self.assertIsNotNone(st.plan)
        self.assertEqual(st.plan.mode, InstallationMode.USB_INSTALL)
        self.assertTrue(st.plan.wipe_disk)

    def test_dual_boot_plan_preserves_windows_and_esp(self):
        esp = make_part(1, 1 * MIB, 512 * MIB, fstype="vfat", is_esp=True, parttype=ESP_GUID)
        win = make_part(2, 513 * MIB, 15 * GIB, fstype="ntfs", label="Windows")
        disk = make_disk(path="/dev/sda", name="sda", size_bytes=40 * GIB, partitions=[esp, win])
        st = WizardState(
            discovery=make_discovery(
                disks=[disk],
                oses=[windows_os(win.path)],
                esps=[esp],
            )
        )
        st.select_mode(InstallationMode.DUAL_BOOT)
        st.select_disk(disk.path)
        self.assertIsNotNone(st.plan, st.plan_error)
        self.assertFalse(st.plan.wipe_disk)
        by_action = [(e.role, e.action, e.path) for e in st.plan.entries]
        self.assertIn((PartitionRole.ESP, PartitionAction.REUSE, esp.path), by_action)
        self.assertIn((PartitionRole.DATA, PartitionAction.PRESERVE, win.path), by_action)
        self.assertFalse(any(e.action in (PartitionAction.FORMAT, PartitionAction.DELETE) for e in st.plan.entries))
        # The existing Windows partition is untouched; the existing ESP is reused
        # read-only in the sense that it is not formatted or wiped.
        win_entries = [e for e in st.plan.entries if e.path == win.path]
        self.assertEqual(win_entries[0].action, PartitionAction.PRESERVE)
        esp_entries = [e for e in st.plan.entries if e.path == esp.path]
        self.assertEqual(esp_entries[0].action, PartitionAction.REUSE)
        created = [e for e in st.plan.entries if e.action == PartitionAction.CREATE]
        self.assertTrue(created)
        self.assertTrue(all(e.start_bytes >= win.end_bytes for e in created))

    def test_dual_boot_with_no_free_space_reports_error(self):
        esp = make_part(1, 1 * MIB, 512 * MIB, fstype="vfat", is_esp=True, parttype=ESP_GUID)
        win = make_part(2, 513 * MIB, 39 * GIB, fstype="ntfs", label="Windows")
        disk = make_disk(path="/dev/sda", name="sda", size_bytes=40 * GIB, partitions=[esp, win])
        st = WizardState(
            discovery=make_discovery(disks=[disk], oses=[windows_os(win.path)], esps=[esp])
        )
        st.select_mode(InstallationMode.DUAL_BOOT)
        st.select_disk(disk.path)
        self.assertIsNone(st.plan)
        self.assertTrue(
            any(word in st.plan_error.lower() for word in ("free", "unallocated", "space", "shrink", "resize")),
            st.plan_error,
        )

    def test_select_mode_resets_previous_selection_and_manual_assignments(self):
        st = self._erase_state()
        st.manual["/dev/sda1"] = ("root", False)
        st.allow_os_overwrite = True
        st.select_mode(InstallationMode.MANUAL)
        self.assertIsNone(st.disk_path)
        self.assertIsNone(st.plan)
        self.assertEqual(st.manual, {})
        self.assertFalse(st.allow_os_overwrite)

    def test_free_bytes_on_blank_disk_equals_capacity_minus_reserved(self):
        disk = make_disk(path="/dev/sdb", name="sdb", size_bytes=40 * GIB, partitions=[])
        st = WizardState(discovery=make_discovery(disks=[disk]))
        self.assertGreater(st.free_bytes_on_disk("/dev/sdb"), 39 * GIB)
        self.assertLessEqual(st.free_bytes_on_disk("/dev/sdb"), 40 * GIB)


class ManualStateTests(unittest.TestCase):
    def _manual_state(self, *, firmware=FirmwareMode.UEFI, with_esp=True):
        parts = []
        if with_esp:
            parts.append(make_part(1, 1 * MIB, 512 * MIB, fstype="vfat", is_esp=True, parttype=ESP_GUID))
        parts.append(make_part(len(parts) + 1, 513 * MIB, 9 * GIB, fstype="ntfs", label="Windows"))
        parts.append(make_part(len(parts) + 1, 513 * MIB + 9 * GIB, 4 * GIB, fstype="ext4", label="Linux"))
        disk = make_disk(path="/dev/sda", name="sda", size_bytes=40 * GIB, partitions=parts)
        oses = [windows_os(parts[1 if with_esp else 0].path), linux_os(parts[-1].path)]
        esps = [parts[0]] if with_esp else []
        return disk, WizardState(discovery=make_discovery(firmware=firmware, disks=[disk], oses=oses, esps=esps))

    def test_default_manual_marks_all_preserved_and_auto_reuses_existing_esp(self):
        disk, st = self._manual_state()
        st.select_mode(InstallationMode.MANUAL)
        st.select_disk(disk.path)
        # Selecting the disk seeds default "preserve" assignments for existing partitions.
        self.assertEqual(set(st.manual), {p.path for p in disk.partitions})
        self.assertTrue(all(role == "preserve" and not fmt for role, fmt in st.manual.values()))
        self.assertTrue(st.rebuild_plan())
        self.assertTrue(all(role == "preserve" and not fmt for role, fmt in st.manual.values()))
        self.assertIsNotNone(st.plan)
        by_role_action = {(e.role, e.action) for e in st.plan.entries}
        self.assertIn((PartitionRole.ESP, PartitionAction.REUSE), by_role_action)
        self.assertIn((PartitionRole.ROOT, PartitionAction.CREATE), by_role_action)
        self.assertFalse(st.allow_os_overwrite)

    def test_formatting_existing_os_partition_requires_explicit_overwrite(self):
        disk, st = self._manual_state()
        st.select_mode(InstallationMode.MANUAL)
        st.select_disk(disk.path)
        win_path = disk.partitions[1].path
        st.set_manual(win_path, "root", True)
        self.assertIsNone(st.plan)
        self.assertTrue(st.needs_overwrite_confirmation())
        self.assertTrue(st.confirm_manual_overwrite())
        self.assertTrue(st.allow_os_overwrite)
        self.assertIsNotNone(st.plan)
        root_entry = next(e for e in st.plan.entries if e.role == PartitionRole.ROOT)
        self.assertEqual(root_entry.path, win_path)
        self.assertEqual(root_entry.action, PartitionAction.FORMAT)

    def test_reusing_existing_linux_root_without_format_is_allowed(self):
        disk, st = self._manual_state(firmware=FirmwareMode.BIOS, with_esp=False)
        st.select_mode(InstallationMode.MANUAL)
        st.select_disk(disk.path)
        linux_path = disk.partitions[-1].path
        st.set_manual(linux_path, "root", False)
        self.assertIsNotNone(st.plan, st.plan_error)
        self.assertFalse(st.allow_os_overwrite)
        root_entry = next(e for e in st.plan.entries if e.role == PartitionRole.ROOT)
        self.assertEqual(root_entry.action, PartitionAction.REUSE)
        self.assertEqual(root_entry.path, linux_path)

    def test_set_manual_clears_previous_overwrite_authorization(self):
        disk, st = self._manual_state()
        st.select_mode(InstallationMode.MANUAL)
        st.select_disk(disk.path)
        st.set_manual(disk.partitions[1].path, "root", True)
        self.assertTrue(st.needs_overwrite_confirmation())
        # A new edit revokes the pending confirmation (the caller must tick again).
        st.set_manual(disk.partitions[1].path, "root", True)
        self.assertFalse(st.allow_os_overwrite)
        self.assertTrue(st.needs_overwrite_confirmation())

    def test_needs_overwrite_confirmation_false_for_non_manual_or_valid_plan(self):
        disk, st = self._manual_state()
        st.select_mode(InstallationMode.ERASE_DISK)
        st.select_disk(disk.path)
        self.assertIsNotNone(st.plan)
        self.assertFalse(st.needs_overwrite_confirmation())
        st.plan = None
        st.plan_error = "some unrelated failure"
        self.assertFalse(st.needs_overwrite_confirmation())
        self.assertFalse(st.confirm_manual_overwrite())


class ConfigBuildingTests(unittest.TestCase):
    def _state(self):
        disk = make_disk(path="/dev/sda", name="sda", size_bytes=30 * GIB)
        st = WizardState(discovery=make_discovery(disks=[disk], firmware=FirmwareMode.UEFI))
        st.select_disk("/dev/sda")
        st.username = "alice"
        st.full_name = "Alice Tester"
        st.hostname = "kacs-lab"
        st.password = "correct-horse-battery"
        return st

    def test_build_config_requires_plan_and_disk(self):
        st = WizardState()
        with self.assertRaises(InstallerError):
            st.build_config()
        st = WizardState(discovery=make_discovery(disks=[]))
        st.plan = None
        st.plan_error = ""
        st.disk_path = "/dev/sda"
        with self.assertRaises(InstallerError):
            st.build_config()

    def test_build_config_is_valid_and_phrase_excludes_password(self):
        st = self._state()
        config = st.build_config()
        validate_config(config)
        self.assertEqual(config.username, "alice")
        self.assertEqual(config.locale, "en_US.UTF-8")
        self.assertEqual(config.mode, InstallationMode.ERASE_DISK)
        phrase = expected_confirmation_phrase(config)
        self.assertNotIn(config.password, phrase)
        self.assertTrue(phrase.startswith("ERASE "))

    def test_language_and_keyboard_helpers(self):
        st = self._state()
        st.apply_language("de_DE")
        self.assertEqual(st.locale, "de_DE.UTF-8")
        st.apply_language("en_US.UTF-8")
        self.assertEqual(st.locale, "en_US.UTF-8")
        st.apply_language("xx_XX")  # unknown values leave state unchanged
        self.assertEqual(st.locale, "en_US.UTF-8")
        st.apply_keyboard("us-intl")
        self.assertEqual((st.keyboard_layout, st.keyboard_variant), ("us", "intl"))
        st.apply_keyboard("de", "nodeadkeys")
        self.assertEqual((st.keyboard_layout, st.keyboard_variant), ("de", "nodeadkeys"))

    def test_summary_dict_and_human_size(self):
        st = self._state()
        st.select_disk("/dev/sda")
        summary = st.summary_dict()
        self.assertEqual(summary["mode"], InstallationMode.ERASE_DISK)
        self.assertEqual(summary["disk"].path, "/dev/sda")
        self.assertIsNotNone(summary["plan"])
        self.assertEqual(summary["firmware"], FirmwareMode.UEFI)
        self.assertEqual(human_size(-5), "0 B")
        self.assertEqual(human_size(512), "512 B")
        self.assertEqual(human_size(1024), "1.0 KiB")
        self.assertEqual(human_size(40 * GIB), "40.0 GiB")
        self.assertEqual(human_size(1024**5), "1024.0 TiB")


if __name__ == "__main__":
    unittest.main()
