"""Unit tests for installer validation, authorization and partition planning."""

from __future__ import annotations

import copy
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kacs_test_helpers import ALIGNMENT, ESP_GUID, GIB, MIB, FirmwareMode  # noqa: E402

from kacs_installer.errors import SafetyError, ValidationError
from kacs_installer.model import (
    Authorization,
    InstallConfig,
    InstallationMode,
    PartitionAction,
    PartitionPlan,
    PartitionRole,
    authorize,
    compute_plan_digest,
    detect_firmware,
    expected_confirmation_phrase,
    verify_authorization,
)
from kacs_installer.planning import (
    LayoutOptions,
    ManualAssignment,
    build_manual_plan,
    free_ranges,
    plan_dual_boot,
    plan_erase_disk,
    validate_plan,
)
from kacs_installer.validation import (
    validate_config,
    validate_hostname,
    validate_keyboard,
    validate_locale,
    validate_password,
    validate_timezone,
    validate_username,
)


def make_base_config(plan, *, disk="/dev/sda", firmware=FirmwareMode.UEFI, mode=InstallationMode.ERASE_DISK):
    return InstallConfig(
        mode=mode,
        disk_path=disk,
        plan=plan,
        firmware=firmware,
        locale="en_US.UTF-8",
        keyboard_layout="us",
        timezone="UTC",
        username="alice",
        full_name="Alice Tester",
        hostname="kacs-test",
        password="correct-horse-battery",
    )


class ValidationTests(unittest.TestCase):
    def test_valid_user_inputs(self):
        validate_username("alice")
        validate_username("_builder-1")
        validate_password("correct-horse-battery", "alice")
        validate_hostname("kacs-test")
        validate_hostname("k1")
        validate_locale("en_US.UTF-8")
        validate_keyboard("us")
        validate_timezone("UTC")
        validate_timezone("Europe/London")

    def test_invalid_usernames(self):
        for value in ("", "Alice", "1alice", "al ice", "root", "kali", "a" * 33, "alice;rm"):
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    validate_username(value)

    def test_password_policy(self):
        for value in ("", "short", "x" * 129, "with:colon", "line\nbreak", "Alice"):
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    validate_password(value, "alice")

    def test_hostname_policy(self):
        for value in ("", "-bad", "bad-", "bad_host", "a" * 64, "12345", "bad host"):
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    validate_hostname(value)

    def test_timezone_traversal_rejected(self):
        for value in ("../etc/passwd", "Europe/../../etc/passwd", "bad timezone", ""):
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    validate_timezone(value)

    def test_unknown_timezone_rejected_by_curated_list(self):
        with self.assertRaises(ValidationError):
            validate_timezone("Mars/Olympus_Mons")

    def test_locale_and_keyboard_validation(self):
        for value in ("not-a-locale", "xx_YY.UTF-8", ""):
            with self.subTest(locale=value):
                with self.assertRaises(ValidationError):
                    validate_locale(value)
        for value in ("", "UPPER", "a b", "x"):
            with self.subTest(layout=value):
                with self.assertRaises(ValidationError):
                    validate_keyboard(value)

    def test_keyboard_variant_validation(self):
        with self.assertRaises(ValidationError):
            validate_keyboard("us", "intl;rm")
        validate_keyboard("us", "intl")

    def test_firmware_detection(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(detect_firmware(str(Path(tmp) / "missing")), FirmwareMode.BIOS)
            (Path(tmp) / "efi").mkdir()
            self.assertEqual(detect_firmware(str(Path(tmp) / "efi")), FirmwareMode.UEFI)

    def test_config_rejects_bad_password(self):
        plan = plan_erase_disk(
            self._disk(), firmware=FirmwareMode.UEFI
        )
        config = make_base_config(plan)
        config.password = "short"
        with self.assertRaises(ValidationError):
            validate_config(config)

    def _disk(self):
        from kacs_test_helpers import make_disk

        return make_disk(size_bytes=20 * GIB)


class AuthorizationTests(unittest.TestCase):
    def setUp(self):
        from kacs_test_helpers import make_disk

        self.disk = make_disk(size_bytes=20 * GIB)
        self.plan = plan_erase_disk(self.disk, firmware=FirmwareMode.UEFI)
        self.config = make_base_config(self.plan)

    def test_phrase_and_digest_bind_to_plan(self):
        phrase = expected_confirmation_phrase(self.config)
        self.assertTrue(phrase.startswith("ERASE sda "))
        self.assertEqual(len(phrase.split()[-1]), 4)
        auth = authorize(self.config, phrase)
        verify_authorization(self.config, auth)
        self.assertEqual(auth.plan_digest, compute_plan_digest(self.config))

    def test_wrong_phrase_rejected(self):
        with self.assertRaises(ValidationError):
            authorize(self.config, "ERASE sda 0000")

    def test_missing_authorization_rejected(self):
        with self.assertRaises(SafetyError):
            verify_authorization(self.config, None)
        with self.assertRaises(SafetyError):
            verify_authorization(self.config, Authorization("x", "y", False))

    def test_plan_change_invalidates_authorization(self):
        auth = authorize(self.config, expected_confirmation_phrase(self.config))
        self.config.hostname = "different-host"
        with self.assertRaises(SafetyError):
            verify_authorization(self.config, auth)

    def test_password_not_serialized_in_public_config(self):
        text = self.config.to_json()
        self.assertNotIn(self.config.password, text)
        self.assertNotIn("correct-horse-battery", self.config.public_dict().__str__())
        self.assertIn(self.config.password, self.config.to_json(include_password=True))


class ErasePlanningTests(unittest.TestCase):
    def test_erase_uefi_layout(self):
        from kacs_test_helpers import make_disk

        disk = make_disk(size_bytes=20 * GIB)
        plan = plan_erase_disk(disk, firmware=FirmwareMode.UEFI)
        self.assertTrue(plan.wipe_disk)
        self.assertEqual(plan.partition_table, "gpt")
        roles = [e.role for e in plan.entries]
        self.assertEqual(roles, [PartitionRole.ESP, PartitionRole.ROOT, PartitionRole.SWAP])
        esp, root, swap = plan.entries
        self.assertEqual(esp.start_bytes, ALIGNMENT)
        self.assertEqual(esp.size_bytes, 512 * MIB)
        self.assertEqual(esp.filesystem, "vfat")
        self.assertTrue(esp.mountpoint == "/boot/efi")
        self.assertEqual(root.filesystem, "ext4")
        self.assertEqual(swap.filesystem, "swap")
        self.assertGreaterEqual(root.size_bytes, 8 * GIB)
        self.assertEqual(swap.size_bytes, 2 * GIB)
        self.assertEqual(root.start_bytes, esp.end_bytes)
        self.assertEqual(swap.start_bytes, root.end_bytes)
        self.assertEqual(swap.end_bytes, 20 * GIB - MIB)
        self.assertEqual(root.start_bytes % ALIGNMENT, 0)
        self.assertEqual(root.size_bytes % ALIGNMENT, 0)

    def test_erase_with_home_on_larger_disk(self):
        from kacs_test_helpers import make_disk

        disk = make_disk(size_bytes=64 * GIB)
        plan = plan_erase_disk(disk, firmware=FirmwareMode.UEFI, options=LayoutOptions(separate_home=True))
        roles = [e.role for e in plan.entries]
        self.assertEqual(roles, [PartitionRole.ESP, PartitionRole.ROOT, PartitionRole.HOME, PartitionRole.SWAP])
        home = plan.role_entries(PartitionRole.HOME)[0]
        self.assertEqual(home.mountpoint, "/home")
        self.assertGreaterEqual(home.size_bytes, 1 * GIB)
        self.assertLess(home.size_bytes, disk.size_bytes // 2)
        validate_plan(plan, disk)

    def test_erase_bios_gpt_has_bios_grub(self):
        from kacs_test_helpers import make_disk

        disk = make_disk(size_bytes=20 * GIB)
        plan = plan_erase_disk(disk, firmware=FirmwareMode.BIOS)
        self.assertEqual(plan.entries[0].role, PartitionRole.BIOS_GRUB)
        self.assertEqual(plan.entries[0].size_bytes, 1 * MIB)
        self.assertEqual(plan.entries[0].start_bytes, ALIGNMENT)
        self.assertFalse(any(e.role == PartitionRole.ESP for e in plan.entries))
        validate_plan(plan, disk)

    def test_erase_small_disk_rejected(self):
        from kacs_test_helpers import make_disk

        disk = make_disk(size_bytes=5 * GIB)
        with self.assertRaises(ValidationError):
            plan_erase_disk(disk, firmware=FirmwareMode.UEFI)

    def test_erase_live_disk_rejected(self):
        from kacs_test_helpers import make_disk

        disk = make_disk(size_bytes=20 * GIB, live=True)
        with self.assertRaises(SafetyError):
            plan_erase_disk(disk, firmware=FirmwareMode.UEFI)

    def test_usb_install_requires_usb_kind(self):
        from kacs_test_helpers import make_disk

        sata = make_disk(size_bytes=20 * GIB)
        with self.assertRaises(SafetyError):
            plan_erase_disk(sata, firmware=FirmwareMode.UEFI, mode=InstallationMode.USB_INSTALL)
        usb = make_disk(kind=__import__("kacs_installer.model", fromlist=["DiskKind"]).DiskKind.USB, tran="usb", size_bytes=20 * GIB)
        plan = plan_erase_disk(usb, firmware=FirmwareMode.UEFI, mode=InstallationMode.USB_INSTALL)
        self.assertEqual(plan.mode, InstallationMode.USB_INSTALL)
        self.assertIn("INSTALL USB", expected_confirmation_phrase(make_base_config(plan, mode=InstallationMode.USB_INSTALL)))

    def test_erase_plan_with_existing_os_sets_flag_and_note(self):
        from kacs_test_helpers import make_disk, make_part, os_result, windows_os

        part = make_part(1, MIB * 2, 4 * GIB, fstype="ntfs")
        disk = make_disk(size_bytes=20 * GIB, partitions=[part])
        plan = plan_erase_disk(
            disk, firmware=FirmwareMode.UEFI, os_result=os_result(windows_os(part.path), esps=[])
        )
        self.assertTrue(plan.allow_os_overwrite)
        self.assertTrue(any("Existing" in o.name or "Windows" in o.name for o in plan.existing_os))
        self.assertTrue(any("erased" in note.lower() for note in plan.notes))


class DualBootPlanningTests(unittest.TestCase):
    def setUp(self):
        from kacs_test_helpers import make_disk, make_part

        self.esp = make_part(1, MIB, 512 * MIB, fstype="vfat", label="SYSTEM", is_esp=True, parttype=ESP_GUID)
        self.win = make_part(2, 513 * MIB, 15 * GIB, fstype="ntfs", label="Windows")
        end = self.win.end_bytes
        self.free_start = ((end + ALIGNMENT - 1) // ALIGNMENT) * ALIGNMENT
        self.disk = make_disk(size_bytes=40 * GIB, partitions=[self.esp, self.win])
        self.os_result = __import__("kacs_test_helpers", fromlist=["os_result"]).os_result(
            __import__("kacs_test_helpers", fromlist=["windows_os"]).windows_os(self.win.path),
            esps=[self.esp],
        )

    def test_dual_boot_reuses_esp_and_preserves_windows(self):
        plan = plan_dual_boot(self.disk, firmware=FirmwareMode.UEFI, os_result=self.os_result)
        self.assertFalse(plan.wipe_disk)
        self.assertEqual(plan.mode, InstallationMode.DUAL_BOOT)
        self.assertTrue(plan.esp_share_authorized)
        actions = {e.action for e in plan.entries}
        self.assertNotIn(PartitionAction.FORMAT, actions)
        self.assertNotIn(PartitionAction.DELETE, actions)
        esp_entries = [e for e in plan.entries if e.role == PartitionRole.ESP]
        self.assertEqual(len(esp_entries), 1)
        self.assertEqual(esp_entries[0].action, PartitionAction.REUSE)
        self.assertEqual(esp_entries[0].path, self.esp.path)
        preserved = [e for e in plan.entries if e.action == PartitionAction.PRESERVE]
        self.assertEqual([e.path for e in preserved], [self.win.path])
        root = plan.role_entries(PartitionRole.ROOT)[0]
        self.assertEqual(root.action, PartitionAction.CREATE)
        self.assertGreaterEqual(root.start_bytes, self.free_start)
        validate_plan(plan, self.disk, os_result=self.os_result)

    def test_dual_boot_creates_new_esp_when_missing(self):
        from kacs_test_helpers import make_disk, make_part

        win = make_part(1, MIB, 15 * GIB, fstype="ntfs", label="Windows")
        disk = make_disk(size_bytes=40 * GIB, partitions=[win])
        ores = __import__("kacs_test_helpers", fromlist=["os_result"]).os_result(
            __import__("kacs_test_helpers", fromlist=["windows_os"]).windows_os(win.path)
        )
        plan = plan_dual_boot(disk, firmware=FirmwareMode.UEFI, os_result=ores)
        esp = plan.role_entries(PartitionRole.ESP)[0]
        self.assertEqual(esp.action, PartitionAction.CREATE)
        self.assertTrue(plan.entries and any(e.action == PartitionAction.PRESERVE and e.path == win.path for e in plan.entries))
        validate_plan(plan, disk, os_result=ores)

    def test_dual_boot_requires_detected_os(self):
        from kacs_test_helpers import make_disk

        disk = make_disk(size_bytes=40 * GIB, partitions=[])
        with self.assertRaises(ValidationError):
            plan_dual_boot(disk, firmware=FirmwareMode.UEFI, os_result=None)
        with self.assertRaises(ValidationError):
            plan_dual_boot(disk, firmware=FirmwareMode.UEFI, os_result=os_result_empty())

    def test_dual_boot_rejects_mbr_uefi(self):
        from kacs_test_helpers import make_disk

        disk = make_disk(size_bytes=40 * GIB, ptype="msdos", partitions=[self.win])
        ores = __import__("kacs_test_helpers", fromlist=["os_result"]).os_result(
            __import__("kacs_test_helpers", fromlist=["windows_os"]).windows_os(self.win.path)
        )
        with self.assertRaises(ValidationError):
            plan_dual_boot(disk, firmware=FirmwareMode.UEFI, os_result=ores)

    def test_dual_boot_insufficient_free_space_does_not_touch_existing(self):
        from kacs_test_helpers import make_disk

        full = make_kacs_adjusted_disk(self.disk)
        with self.assertRaises(ValidationError):
            plan_dual_boot(full, firmware=FirmwareMode.UEFI, os_result=self.os_result)

    def test_dual_boot_second_blank_disk_with_os_elsewhere(self):
        from kacs_test_helpers import linux_os, make_disk, os_result

        disk_b = make_disk(path="/dev/sdb", name="sdb", size_bytes=20 * GIB, partitions=[])
        ores = os_result(linux_os("/dev/sda2", disk_path="/dev/sda", name="Kali GNU/Linux"))
        plan = plan_dual_boot(disk_b, firmware=FirmwareMode.UEFI, os_result=ores)
        self.assertFalse(plan.wipe_disk)
        self.assertTrue(any(e.role == PartitionRole.ESP and e.action == PartitionAction.CREATE for e in plan.entries))
        self.assertEqual(plan.existing_os[0].partition_path, "/dev/sda2")
        validate_plan(plan, disk_b, os_result=ores)


class ManualPlanningTests(unittest.TestCase):
    def test_auto_free_space_preserves_existing_partitions(self):
        from kacs_test_helpers import make_disk, make_part, os_result, windows_os

        esp = make_part(1, MIB, 512 * MIB, fstype="vfat", is_esp=True)
        win = make_part(2, 513 * MIB, 15 * GIB, fstype="ntfs", label="Windows")
        disk = make_disk(size_bytes=40 * GIB, partitions=[esp, win])
        ores = os_result(windows_os(win.path), esps=[esp])
        plan = build_manual_plan(
            disk,
            firmware=FirmwareMode.UEFI,
            os_result=ores,
            assignments=[],
            auto_free_space=True,
        )
        # The existing Windows partition is untouched.  The existing ESP is
        # reused only as a mount/boot target (never formatted or deleted).
        preserved = sorted(e.path for e in plan.entries if e.action == PartitionAction.PRESERVE)
        self.assertEqual(preserved, [win.path])
        esp_entry = plan.role_entries(PartitionRole.ESP)[0]
        self.assertEqual(esp_entry.path, esp.path)
        self.assertEqual(esp_entry.action, PartitionAction.REUSE)
        self.assertEqual(esp_entry.keep_data, True)
        self.assertEqual(plan.role_entries(PartitionRole.ROOT)[0].action, PartitionAction.CREATE)
        self.assertTrue(any(e.action == PartitionAction.CREATE and e.role == PartitionRole.SWAP for e in plan.entries))
        self.assertEqual(plan.mode, InstallationMode.MANUAL)
        validate_plan(plan, disk, os_result=ores)

    def test_manual_reuse_root_and_swap_bios(self):
        from kacs_test_helpers import make_disk, make_part

        root = make_part(1, 2 * MIB, 10 * GIB, fstype="ext4", label="old-root")
        swap = make_part(2, (2 * MIB + 10 * GIB + ALIGNMENT), 2 * GIB, fstype="swap")
        disk = make_disk(size_bytes=20 * GIB, ptype="msdos", partitions=[root, swap])
        plan = build_manual_plan(
            disk,
            firmware=FirmwareMode.BIOS,
            os_result=os_result_empty(),
            assignments=[
                ManualAssignment(root.path, "root", format=False),
                ManualAssignment(swap.path, "swap", format=False),
            ],
        )
        self.assertEqual(plan.role_entries(PartitionRole.ROOT)[0].action, PartitionAction.REUSE)
        self.assertEqual(plan.role_entries(PartitionRole.SWAP)[0].action, PartitionAction.REUSE)
        self.assertFalse(plan.wipe_disk)
        validate_plan(plan, disk)

    def test_manual_format_root_on_existing_linux_requires_overwrite_flag(self):
        from kacs_test_helpers import linux_os, make_disk, make_part, os_result

        esp = make_part(1, MIB, 512 * MIB, fstype="vfat", is_esp=True)
        root = make_part(2, 513 * MIB, 10 * GIB, fstype="ext4")
        disk = make_disk(size_bytes=20 * GIB, partitions=[esp, root])
        ores = os_result(linux_os(root.path), esps=[esp])
        with self.assertRaises(SafetyError):
            build_manual_plan(
                disk,
                firmware=FirmwareMode.UEFI,
                os_result=ores,
                assignments=[ManualAssignment(root.path, "root", format=True)],
            )
        plan = build_manual_plan(
            disk,
            firmware=FirmwareMode.UEFI,
            os_result=ores,
            assignments=[ManualAssignment(root.path, "root", format=True)],
            allow_os_overwrite=True,
        )
        self.assertTrue(plan.allow_os_overwrite)
        self.assertEqual(plan.role_entries(PartitionRole.ROOT)[0].action, PartitionAction.FORMAT)
        # Unassigned existing ESP is reused without formatting when UEFI boot
        # needs a mount target, and is never modified as a data partition.
        self.assertEqual(plan.role_entries(PartitionRole.ESP)[0].action, PartitionAction.REUSE)

    def test_manual_requires_root_and_esp_for_uefi(self):
        from kacs_test_helpers import make_disk, make_part

        root = make_part(1, MIB, 10 * GIB, fstype="ext4")
        disk = make_disk(size_bytes=20 * GIB, partitions=[root])
        with self.assertRaises(ValidationError):
            build_manual_plan(disk, firmware=FirmwareMode.UEFI, os_result=None, assignments=[])
        with self.assertRaises(ValidationError):
            build_manual_plan(
                disk,
                firmware=FirmwareMode.UEFI,
                os_result=None,
                assignments=[ManualAssignment(root.path, "root", format=False)],
            )

    def test_manual_duplicate_roles_rejected(self):
        from kacs_test_helpers import make_disk, make_part

        a = make_part(1, MIB, 9 * GIB, fstype="ext4")
        b = make_part(2, MIB + 9 * GIB, 9 * GIB, fstype="ext4")
        disk = make_disk(size_bytes=20 * GIB, partitions=[a, b])
        with self.assertRaises(ValidationError):
            build_manual_plan(
                disk,
                firmware=FirmwareMode.BIOS,
                os_result=None,
                assignments=[ManualAssignment(a.path, "root"), ManualAssignment(b.path, "root")],
            )

    def test_manual_unknown_partition_rejected(self):
        from kacs_test_helpers import make_disk

        disk = make_disk(size_bytes=20 * GIB)
        with self.assertRaises(ValidationError):
            build_manual_plan(
                disk,
                firmware=FirmwareMode.BIOS,
                os_result=None,
                assignments=[ManualAssignment("/dev/sda9", "root")],
            )

    def test_manual_delete_existing_os_requires_flag(self):
        from kacs_test_helpers import linux_os, make_disk, make_part, os_result

        root = make_part(1, MIB, 10 * GIB, fstype="ext4")
        newroot = make_part(2, MIB + 10 * GIB, 8 * GIB, fstype="ext4")
        disk = make_disk(size_bytes=20 * GIB, partitions=[root, newroot])
        ores = os_result(linux_os(root.path))
        with self.assertRaises(SafetyError):
            build_manual_plan(
                disk,
                firmware=FirmwareMode.BIOS,
                os_result=ores,
                assignments=[
                    ManualAssignment(root.path, "delete"),
                    ManualAssignment(newroot.path, "root", format=True),
                ],
            )
        plan = build_manual_plan(
            disk,
            firmware=FirmwareMode.BIOS,
            os_result=ores,
            assignments=[
                ManualAssignment(root.path, "delete"),
                ManualAssignment(newroot.path, "root", format=True),
            ],
            allow_os_overwrite=True,
        )
        self.assertTrue(any(e.action == PartitionAction.DELETE for e in plan.entries))


class PlanValidationTests(unittest.TestCase):
    def setUp(self):
        from kacs_test_helpers import make_disk

        self.disk = make_disk(size_bytes=20 * GIB)
        self.plan = plan_erase_disk(self.disk, firmware=FirmwareMode.UEFI)

    def test_validate_plan_rejects_wrong_disk_and_live(self):
        from kacs_test_helpers import make_disk

        other = make_disk(path="/dev/sdb", name="sdb", size_bytes=20 * GIB)
        with self.assertRaises(SafetyError):
            validate_plan(self.plan, other)
        with self.assertRaises(SafetyError):
            validate_plan(self.plan, make_disk(size_bytes=20 * GIB, live=True))

    def test_validate_plan_rejects_dual_boot_format(self):
        from kacs_test_helpers import make_part

        esp = make_part(1, MIB, 512 * MIB, fstype="vfat", is_esp=True)
        root = make_part(2, 513 * MIB, 10 * GIB, fstype="ext4")
        disk = make_disk_for_format_test([esp, root])
        plan = PartitionPlan(
            disk_path=disk.path,
            mode=InstallationMode.DUAL_BOOT,
            firmware=FirmwareMode.UEFI,
            partition_table="gpt",
            entries=[
                copy.deepcopy(self.plan.entries[0]).__class__(
                    role=PartitionRole.ESP,
                    action=PartitionAction.REUSE,
                    path=esp.path,
                    number=1,
                    start_bytes=esp.start_bytes,
                    size_bytes=esp.size_bytes,
                    filesystem="vfat",
                    mountpoint="/boot/efi",
                ),
                copy.deepcopy(self.plan.entries[0]).__class__(
                    role=PartitionRole.ROOT,
                    action=PartitionAction.FORMAT,
                    path=root.path,
                    number=2,
                    start_bytes=root.start_bytes,
                    size_bytes=root.size_bytes,
                    filesystem="ext4",
                    mountpoint="/",
                ),
            ],
            wipe_disk=False,
        )
        with self.assertRaises(SafetyError):
            validate_plan(plan, disk)

    def test_validate_plan_rejects_wipe_outside_erase_modes(self):
        import copy

        plan = copy.deepcopy(self.plan)
        plan.mode = InstallationMode.MANUAL
        with self.assertRaises(SafetyError):
            validate_plan(plan, self.disk)

    def test_validate_plan_rejects_missing_esp_on_uefi(self):
        import copy

        plan = copy.deepcopy(self.plan)
        plan.entries = [e for e in plan.entries if e.role != PartitionRole.ESP]
        with self.assertRaises(SafetyError):
            validate_plan(plan, self.disk)

    def test_validate_plan_rejects_overlap_and_unaligned(self):
        import copy

        plan = copy.deepcopy(self.plan)
        root = next(e for e in plan.entries if e.role == PartitionRole.ROOT)
        root.start_bytes = root.start_bytes + 512
        with self.assertRaises(SafetyError):
            validate_plan(plan, self.disk)
        plan = copy.deepcopy(self.plan)
        swap = next(e for e in plan.entries if e.role == PartitionRole.SWAP)
        swap.start_bytes = root.start_bytes
        swap.size_bytes = root.size_bytes
        with self.assertRaises(SafetyError):
            validate_plan(plan, self.disk)

    def test_validate_plan_rejects_foreign_partition_path(self):
        from kacs_test_helpers import make_part

        plan = plan_erase_disk(self.disk, firmware=FirmwareMode.BIOS)
        plan.wipe_disk = False
        plan.entries[0] = type(plan.entries[0])(
            role=PartitionRole.BIOS_GRUB,
            action=PartitionAction.FORMAT,
            path="/dev/sda9",
            number=9,
            start_bytes=MIB,
            size_bytes=MIB,
            filesystem="ext4",
        )
        with self.assertRaises(SafetyError):
            validate_plan(plan, self.disk)

    def test_free_ranges(self):
        from kacs_test_helpers import make_disk, make_part

        p1 = make_part(1, 1 * MIB, 4 * GIB)
        p2 = make_part(2, 5 * GIB, 4 * GIB)
        disk = make_disk(size_bytes=12 * GIB, partitions=[p1, p2])
        ranges = free_ranges(disk)
        self.assertEqual(len(ranges), 2)
        self.assertEqual(ranges[0], (p1.end_bytes, 5 * GIB))
        self.assertEqual(ranges[1], (p2.end_bytes, 12 * GIB - MIB))


def os_result_empty():
    from kacs_installer.model import OSDetectionResult

    return OSDetectionResult()


def make_disk_for_format_test(parts):
    from kacs_test_helpers import make_disk

    size = make_disk().size_bytes
    return make_disk(size_bytes=size, partitions=parts)


def make_kacs_adjusted_disk(disk):
    """Return a disk whose partitions fill the whole disk, leaving no free space."""
    from kacs_test_helpers import make_disk, make_part

    last_end = max(p.end_bytes for p in disk.partitions)
    filler = make_part(
        len(disk.partitions) + 1,
        ((last_end + ALIGNMENT - 1) // ALIGNMENT) * ALIGNMENT,
        disk.size_bytes - MIB - ((last_end + ALIGNMENT - 1) // ALIGNMENT) * ALIGNMENT,
        fstype="ntfs",
        label="Filler",
    )
    return make_disk(size_bytes=disk.size_bytes, partitions=list(disk.partitions) + [filler])


if __name__ == "__main__":
    unittest.main()
