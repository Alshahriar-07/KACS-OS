"""Unit tests for installer backend safety, logging, config, bootloader and engine."""

from __future__ import annotations

import hashlib
import logging
import os
import shutil
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kacs_test_helpers import GIB, MIB, ESP_GUID, make_disk, make_part, os_result, windows_os  # noqa: E402

from kacs_installer.base_install import BaseInstaller  # noqa: E402
from kacs_installer.bootloader import BootloaderManager  # noqa: E402
from kacs_installer.command_runner import CommandResult, CommandRunner  # noqa: E402
from kacs_installer.discovery import classify_disk, parse_lsblk, parse_proc_mounts  # noqa: E402
from kacs_installer.engine import InstallerEngine  # noqa: E402
from kacs_installer.errors import (  # noqa: E402
    CancelledError,
    CommandError,
    SafetyError,
    VerificationError,
)
from kacs_installer.install_log import InstallLogger  # noqa: E402
from kacs_installer.model import (  # noqa: E402
    Authorization,
    DiskKind,
    ExecutionPermit,
    FirmwareMode,
    InstallConfig,
    InstallationMode,
    PartitionAction,
    PartitionPlan,
    PartitionRole,
    ResolvedPartition,
    authorize,
    compute_partition_plan_digest,
    compute_plan_digest,
    expected_confirmation_phrase,
)
from kacs_installer.partitioner import PartitionExecutor  # noqa: E402
from kacs_installer.planning import plan_erase_disk  # noqa: E402
from kacs_installer.system_config import SystemConfigurator  # noqa: E402
from kacs_installer.verify import InstallVerifier, grub_menu_labels  # noqa: E402


class FakeRunner:
    """Deterministic runner that records calls and optionally mutates a fake target."""

    def __init__(self, handler=None, logger=None):
        self.handler = handler
        self.calls: list[tuple[list[str], dict]] = []
        self.logger = logger
        self.default_cancel_event = None
        self.dry_run = False

    def run(self, args, **kwargs):
        cmd = [str(a) for a in args]
        self.calls.append((cmd, kwargs))
        outcome = self.handler(cmd, kwargs) if self.handler else (0, "", "")
        if isinstance(outcome, CommandResult):
            return outcome
        if outcome is None:
            outcome = (0, "", "")
        if isinstance(outcome, int):
            outcome = (outcome, "", "")
        rc, out, err = outcome
        result = CommandResult(cmd, rc, out, err, 0.0, " ".join(cmd))
        if kwargs.get("check") and rc != 0:
            raise CommandError(f"Command failed (exit {rc}): {' '.join(cmd)}\n{err}", result)
        return result

    def commands(self) -> list[list[str]]:
        return [cmd for cmd, _ in self.calls]


def make_install_config(plan=None, *, mode=InstallationMode.ERASE_DISK, disk="/dev/sda"):
    if plan is None:
        plan = plan_erase_disk(make_disk(size_bytes=20 * GIB), firmware=FirmwareMode.UEFI)
    return InstallConfig(
        mode=mode,
        disk_path=disk,
        plan=plan,
        firmware=FirmwareMode.UEFI,
        locale="en_US.UTF-8",
        keyboard_layout="us",
        timezone="UTC",
        username="alice",
        full_name="Alice Tester",
        hostname="kacs-test",
        password="correct-horse-battery",
    )


class CommandRunnerTests(unittest.TestCase):
    def test_success_output_and_redaction(self):
        with tempfile.TemporaryDirectory() as tmp:
            log_path = Path(tmp) / "install.log"
            logger = InstallLogger(log_path)
            logger.register_secret("super-secret-value")
            runner = CommandRunner(logger)
            result = runner.run(
                [sys.executable, "-c", "import sys; print('ok', sys.argv[1])", "super-secret-value"],
                timeout=30,
            )
            self.assertEqual(result.returncode, 0)
            self.assertIn("ok super-secret-value", result.stdout)
            text = log_path.read_text(encoding="utf-8")
            self.assertNotIn("super-secret-value", text)
            self.assertIn("***REDACTED***", text)
            logger.close()

    def test_stdin_input_supported_and_not_logged(self):
        logger = InstallLogger(None)
        runner = CommandRunner(logger)
        result = runner.run(
            [sys.executable, "-c", "import sys; print(sys.stdin.read().strip())"],
            input_text="alice:correct-horse-battery\n",
            redact_values=("correct-horse-battery",),
            timeout=30,
        )
        self.assertEqual(result.stdout.strip(), "alice:correct-horse-battery")
        self.assertNotIn("correct-horse-battery", "\n".join(logger.lines))

    def test_failure_timeout_cancel_and_dry_run(self):
        logger = InstallLogger(None)
        runner = CommandRunner(logger)
        with self.assertRaises(CommandError):
            runner.run([sys.executable, "-c", "import sys; sys.exit(3)"], timeout=30)
        with self.assertRaises(CommandError) as ctx:
            runner.run([sys.executable, "-c", "import time; time.sleep(5)"], timeout=0.3)
        self.assertIn("timed out", str(ctx.exception))
        event = threading.Event()
        event.set()
        with self.assertRaises(CancelledError):
            runner.run([sys.executable, "-c", "print(1)"], cancel_event=event, timeout=30)
        with self.assertRaises(CommandError):
            runner.run(["definitely-not-a-real-program-kacs"], timeout=5)
        dry = CommandRunner(logger, dry_run=True)
        res = dry.run(["parted", "/dev/does-not-exist", "print"], timeout=5)
        self.assertEqual(res.returncode, 0)
        self.assertEqual(res.stdout, "")


class InstallLoggerTests(unittest.TestCase):
    def test_redaction_patterns_and_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "x.log"
            logger = InstallLogger(path)
            logger.register_secret("hunter2-secret")
            logger.info("password=hunter2-secret psk:topsecret")
            logger.info("custom hunter2-secret")
            logger.close()
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("hunter2-secret", text)
            self.assertNotIn("topsecret", text)
            self.assertIn("password=***REDACTED***", text)
            self.assertIn("***REDACTED***", text)
            self.assertIn("custom ***REDACTED***", text)


class DiscoveryParsingTests(unittest.TestCase):
    def test_parse_proc_mounts_decodes_escapes(self):
        text = (
            "/dev/sda1 /boot/efi vfat rw 0 0\n"
            "/dev/sdb1 /media/KACS\\040OS ext4 ro 0 0\n"
            "tmpfs /run tmpfs rw 0 0\n"
        )
        mounts = parse_proc_mounts(text)
        self.assertEqual(mounts[0], ("/dev/sda1", "/boot/efi", "vfat"))
        self.assertEqual(mounts[1], ("/dev/sdb1", "/media/KACS OS", "ext4"))

    def test_classify_disks(self):
        self.assertEqual(classify_disk("sda", "sata", True), DiskKind.HDD)
        self.assertEqual(classify_disk("sda", "sata", False), DiskKind.SATA_SSD)
        self.assertEqual(classify_disk("nvme0n1", "nvme", False), DiskKind.NVME)
        self.assertEqual(classify_disk("sdb", "usb", True), DiskKind.USB)
        self.assertEqual(classify_disk("vda", "", False, "QEMU HARDDISK"), DiskKind.VIRTUAL)
        self.assertEqual(classify_disk("loop0", "", False), DiskKind.VIRTUAL)

    def test_parse_lsblk_tree_and_esp(self):
        data = {
            "blockdevices": [
                {
                    "name": "sda", "path": "/dev/sda", "type": "disk", "size": 40 * GIB,
                    "model": "Test", "tran": "sata", "rota": False, "rm": False, "ro": False,
                    "pttype": "gpt",
                    "children": [
                        {"name": "sda1", "path": "/dev/sda1", "type": "part", "size": 512 * MIB,
                         "fstype": "vfat", "parttype": ESP_GUID, "label": "SYSTEM", "mountpoints": []},
                        {"name": "sda2", "path": "/dev/sda2", "type": "part", "size": 15 * GIB,
                         "fstype": "ntfs", "label": "Windows", "mountpoints": ["/media/win"]},
                    ],
                },
                {"name": "loop0", "path": "/dev/loop0", "type": "loop", "size": 2 * GIB},
                {"name": "sr0", "path": "/dev/sr0", "type": "rom", "size": 1 * GIB},
            ]
        }
        disks = parse_lsblk(data)
        self.assertEqual(len(disks), 1)
        disk = disks[0]
        self.assertEqual(disk.ptype, "gpt")
        self.assertEqual(len(disk.partitions), 2)
        self.assertTrue(disk.partitions[0].is_esp)
        self.assertEqual(disk.partitions[0].disk_path, "/dev/sda")
        loops = parse_lsblk(data, include_loop=True)
        self.assertEqual(len(loops), 2)


class BaseInstallerTests(unittest.TestCase):
    def _medium(self, tmp: str, content: bytes = b"fake-squashfs-bytes") -> Path:
        medium = Path(tmp) / "medium"
        (medium / "live").mkdir(parents=True)
        (medium / "live" / "filesystem.squashfs").write_bytes(content)
        digest = hashlib.sha256(content).hexdigest()
        (medium / "sha256sum.txt").write_text(
            f"{digest}  ./live/filesystem.squashfs\n", encoding="utf-8"
        )
        return medium

    def test_integrity_verification_pass_and_tamper_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            medium = self._medium(tmp)
            target = Path(tmp) / "target"
            target.mkdir()
            installer = BaseInstaller(FakeRunner(), InstallLogger(None), target_root=str(target), medium_mount=str(medium))
            ok, note = installer.verify_medium_integrity()
            self.assertTrue(ok)
            self.assertIn("SHA-256 matches", note)
            (medium / "live" / "filesystem.squashfs").write_bytes(b"tampered")
            installer2 = BaseInstaller(FakeRunner(), InstallLogger(None), target_root=str(target), medium_mount=str(medium))
            with self.assertRaises(VerificationError):
                installer2.verify_medium_integrity()

    def test_install_from_squashfs_with_verified_medium(self):
        with tempfile.TemporaryDirectory() as tmp:
            medium = self._medium(tmp)
            target = Path(tmp) / "target"
            target.mkdir()

            def handler(cmd, kwargs):
                if cmd[0] == "unsquashfs" and "-s" in cmd:
                    return (0, "superblock ok", "")
                if cmd[0] == "unsquashfs":
                    dest = Path(cmd[cmd.index("-d") + 1])
                    (dest / "etc").mkdir(parents=True, exist_ok=True)
                    (dest / "etc" / "os-release").write_text('NAME="Kali GNU/Linux"\nPRETTY_NAME="Kali"\n', encoding="utf-8")
                    (dest / "bin").mkdir(parents=True, exist_ok=True)
                    (dest / "bin" / "sh").write_text("#!/bin/sh\n", encoding="utf-8")
                    return (0, "extracted", "")
                return (0, "", "")

            runner = FakeRunner(handler)
            installer = BaseInstaller(runner, InstallLogger(None), target_root=str(target), medium_mount=str(medium))
            with mock.patch("kacs_installer.base_install.shutil.which", return_value="/usr/bin/unsquashfs"):
                kind = installer.install()
            self.assertEqual(kind, "squashfs")
            self.assertIn("SHA-256 matches", installer.integrity_note)
            self.assertTrue((target / "etc" / "fstab").parent.is_dir())
            self.assertTrue(any(c[0] == "unsquashfs" and "-f" in c for c in runner.commands()))

    def test_install_rejects_incomplete_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            medium = self._medium(tmp)
            target = Path(tmp) / "target"
            target.mkdir()
            runner = FakeRunner(lambda cmd, kw: (0, "", ""))
            installer = BaseInstaller(runner, InstallLogger(None), target_root=str(target), medium_mount=str(medium))
            with mock.patch("kacs_installer.base_install.shutil.which", return_value="/usr/bin/unsquashfs"):
                with self.assertRaises(VerificationError):
                    installer.install()


class SystemConfiguratorTests(unittest.TestCase):
    def _populate_target(self, root: Path) -> None:
        (root / "etc" / "sudoers.d").mkdir(parents=True)
        (root / "etc" / "group").write_text(
            "root:x:0:\nsudo:x:27:\naudio:x:29:\nvideo:x:44:\nplugdev:x:46:\nnetdev:x:101:\n",
            encoding="utf-8",
        )
        (root / "etc" / "passwd").write_text(
            "root:x:0:0:root:/root:/bin/bash\nkali:x:1000:1000:Kali:/home/kali:/bin/bash\n",
            encoding="utf-8",
        )
        (root / "etc" / "shadow").write_text(
            "root:*:19000:0:99999:7:::\nkali:!:19000:0:99999:7:::\n", encoding="utf-8"
        )
        (root / "home" / "kali").mkdir(parents=True)

    def test_create_user_removes_live_user_and_uses_chpasswd_stdin(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            self._populate_target(target)
            logger = InstallLogger(None)

            def handler(cmd, kwargs):
                if cmd[0] == "chroot":
                    inner = cmd[2:]
                    if inner[:1] == ["userdel"]:
                        p = target / "etc" / "passwd"
                        p.write_text(
                            "\n".join(l for l in p.read_text(encoding="utf-8").splitlines() if not l.startswith("kali:")) + "\n",
                            encoding="utf-8",
                        )
                        return (0, "", "")
                    if inner[:1] == ["useradd"]:
                        with (target / "etc" / "passwd").open("a", encoding="utf-8") as f:
                            f.write("alice:x:1001:1001:Alice Tester:/home/alice:/bin/bash\n")
                        return (0, "", "")
                    if inner[:1] == ["usermod"]:
                        return (0, "", "")
                    if inner[:1] == ["chpasswd"]:
                        self.assertIn("correct-horse-battery", kwargs.get("input_text", ""))
                        with (target / "etc" / "shadow").open("a", encoding="utf-8") as f:
                            f.write("alice:$6$salt$" + "a" * 40 + ":19000:0:99999:7:::\n")
                        return (0, "", "")
                return (0, "", "")

            runner = FakeRunner(handler, logger)
            cfg = SystemConfigurator(runner, logger, target_root=str(target))
            cfg.create_user("alice", "Alice Tester", "correct-horse-battery")
            passwd = (target / "etc" / "passwd").read_text(encoding="utf-8")
            self.assertNotIn("kali:", passwd)
            self.assertIn("alice:", passwd)
            shadow = (target / "etc" / "shadow").read_text(encoding="utf-8")
            self.assertIn("alice:$6$salt$", shadow)
            # Password never appears in any command argument or log line.
            for cmd, _kwargs in runner.calls:
                self.assertNotIn("correct-horse-battery", " ".join(cmd))
            self.assertNotIn("correct-horse-battery", "\n".join(logger.lines))
            chpasswd_calls = [c for c in runner.commands() if c[:3] == ["chroot", str(target), "chpasswd"]]
            self.assertEqual(len(chpasswd_calls), 1)

    def test_fstab_hostname_keyboard_network_and_timezone(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "target"
            live = Path(tmp) / "live"
            target.mkdir()
            self._populate_target(target)
            (target / "etc" / "locale.gen").parent.mkdir(parents=True, exist_ok=True)
            (target / "etc" / "locale.gen").write_text("# en_US.UTF-8 UTF-8\n", encoding="utf-8")
            (live / "etc" / "NetworkManager" / "system-connections").mkdir(parents=True)
            profile = live / "etc" / "NetworkManager" / "system-connections" / "wifi.nmconnection"
            profile.write_text("[connection]\nid=wifi\n", encoding="utf-8")
            zone = Path(tmp) / "zoneinfo"
            (zone / "UTC").parent.mkdir(parents=True, exist_ok=True)
            (zone / "UTC").write_bytes(b"TZif-fake")
            runner = FakeRunner(lambda cmd, kw: (0, "", ""))
            cfg = SystemConfigurator(runner, InstallLogger(None), target_root=str(target), live_root=str(live))
            config = make_install_config()
            resolved = [
                ResolvedPartition(PartitionRole.ESP, PartitionAction.CREATE, "/dev/sda1", filesystem="vfat", mountpoint="/boot/efi", uuid="EFI-UUID"),
                ResolvedPartition(PartitionRole.ROOT, PartitionAction.CREATE, "/dev/sda2", filesystem="ext4", mountpoint="/", uuid="ROOT-UUID"),
                ResolvedPartition(PartitionRole.HOME, PartitionAction.CREATE, "/dev/sda3", filesystem="ext4", mountpoint="/home", uuid="HOME-UUID"),
                ResolvedPartition(PartitionRole.SWAP, PartitionAction.CREATE, "/dev/sda4", filesystem="swap", mountpoint="swap", uuid="SWAP-UUID"),
            ]
            with mock.patch("kacs_installer.system_config.ZONEINFO_ROOT", zone):
                cfg.configure_system(config, resolved)
            fstab = (target / "etc" / "fstab").read_text(encoding="utf-8")
            for token in ("UUID=ROOT-UUID\t/\text4", "UUID=EFI-UUID\t/boot/efi\tvfat", "UUID=HOME-UUID\t/home\text4", "UUID=SWAP-UUID\tnone\tswap"):
                self.assertIn(token, fstab)
            self.assertEqual((target / "etc" / "hostname").read_text(encoding="utf-8").strip(), "kacs-test")
            self.assertIn("kacs-test", (target / "etc" / "hosts").read_text(encoding="utf-8"))
            self.assertIn('XKBLAYOUT="us"', (target / "etc" / "default" / "keyboard").read_text(encoding="utf-8"))
            self.assertIn("LANG=en_US.UTF-8", (target / "etc" / "default" / "locale").read_text(encoding="utf-8"))
            self.assertEqual((target / "etc" / "timezone").read_text(encoding="utf-8").strip(), "UTC")
            self.assertTrue((target / "etc" / "localtime").is_file())
            copied = target / "etc" / "NetworkManager" / "system-connections" / "wifi.nmconnection"
            self.assertTrue(copied.is_file())
            if os.name == "posix":
                self.assertEqual(copied.stat().st_mode & 0o777, 0o600)
            self.assertIn("KACS_OS_STEP", (target / "etc" / "kacs-release").read_text(encoding="utf-8"))
            commands = runner.commands()
            self.assertTrue(any("locale-gen" in c for c in commands))
            self.assertTrue(any("systemctl" in c and "enable" in c for c in commands))


class BootloaderTests(unittest.TestCase):
    def _setup_uefi_target(self, tmp: str):
        target = Path(tmp) / "target"
        (target / "boot" / "efi" / "EFI" / "BOOT").mkdir(parents=True)
        (target / "boot" / "efi" / "EFI" / "BOOT" / "BOOTX64.EFI").write_bytes(b"windows-fallback")
        (target / "boot" / "efi" / "EFI" / "Microsoft").mkdir(parents=True)
        (target / "boot" / "efi" / "EFI" / "Microsoft" / "bootmgfw.efi").write_bytes(b"windows")
        theme = Path(tmp) / "theme"
        theme.mkdir()
        (theme / "theme.txt").write_text('title-text: "KACS"\n', encoding="utf-8")
        (theme / "grub-background.jpeg").write_bytes(b"jpeg")

        def handler(cmd, kwargs):
            if cmd[0] == "chroot":
                inner = cmd[2:]
                if inner[:1] == ["grub-install"]:
                    kacs = target / "boot" / "efi" / "EFI" / "KACS"
                    kacs.mkdir(parents=True, exist_ok=True)
                    (kacs / "grubx64.efi").write_bytes(b"grub-efi")
                    return (0, "installed", "")
                if inner[:1] == ["efibootmgr"]:
                    return (0, "BootCurrent: 0001\nBoot0001* KACS OS\tHD(1,GPT,...)/File(\\EFI\\KACS\\grubx64.efi)\n", "")
                if inner[:1] == ["grub-mkconfig"]:
                    grub = target / "boot" / "grub"
                    grub.mkdir(parents=True, exist_ok=True)
                    (grub / "grub.cfg").write_text(
                        "menuentry 'KACS OS GNU/Linux' {\n}\nmenuentry 'Windows Boot Manager' {\n}\n",
                        encoding="utf-8",
                    )
                    return (0, "Found Windows Boot Manager on /dev/sda1", "")
                if inner[:1] == ["update-initramfs"]:
                    return (0, "", "")
            return (0, "", "")

        return target, theme, FakeRunner(handler)

    def test_uefi_preserves_existing_efi_boot_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            target, theme, runner = self._setup_uefi_target(tmp)
            config = make_install_config()
            resolved = [
                ResolvedPartition(PartitionRole.ESP, PartitionAction.CREATE, "/dev/sda1", number=1, filesystem="vfat", mountpoint="/boot/efi", uuid="EFI-UUID"),
                ResolvedPartition(PartitionRole.ROOT, PartitionAction.CREATE, "/dev/sda2", number=2, filesystem="ext4", mountpoint="/", uuid="ROOT-UUID"),
            ]
            manager = BootloaderManager(runner, InstallLogger(None), target_root=str(target), theme_source=str(theme))
            result = manager.configure(config, resolved, os_result(windows_os("/dev/sda3")))
            self.assertEqual(result.bootloader, "grub-efi")
            self.assertTrue(result.nvram_entry)
            self.assertTrue(result.fallback_preserved)
            self.assertFalse(result.fallback_created)
            self.assertTrue(result.theme_installed)
            self.assertEqual(
                (target / "boot" / "efi" / "EFI" / "BOOT" / "BOOTX64.EFI").read_bytes(),
                b"windows-fallback",
            )
            self.assertEqual(
                (target / "boot" / "efi" / "EFI" / "Microsoft" / "bootmgfw.efi").read_bytes(),
                b"windows",
            )
            commands = runner.commands()
            self.assertFalse(any("--removable" in c for c in commands))
            self.assertTrue(any("grub-install" in c and "--bootloader-id=KACS" in c for c in commands))
            defaults = (target / "etc" / "default" / "grub").read_text(encoding="utf-8")
            self.assertIn("GRUB_DISABLE_OS_PROBER=false", defaults)
            self.assertIn('GRUB_THEME="/boot/grub/kacs-theme/theme.txt"', defaults)
            self.assertTrue((target / "boot" / "grub" / "grub.cfg").is_file())
            self.assertIn("Windows Boot Manager", result.os_prober_output[0])

    def test_uefi_fails_when_nvram_entry_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "target"
            (target / "boot" / "efi" / "EFI" / "BOOT").mkdir(parents=True)
            theme = Path(tmp) / "theme"
            theme.mkdir()
            (theme / "theme.txt").write_text("t", encoding="utf-8")

            def handler(cmd, kwargs):
                if cmd[0] == "chroot" and cmd[2:3] == ["grub-install"]:
                    kacs = target / "boot" / "efi" / "EFI" / "KACS"
                    kacs.mkdir(parents=True, exist_ok=True)
                    (kacs / "grubx64.efi").write_bytes(b"grub")
                    return (0, "", "")
                if cmd[0] == "chroot" and cmd[2:3] == ["efibootmgr"]:
                    return (0, "BootCurrent: 0001\n", "")
                if cmd[0] == "chroot" and cmd[2:3] == ["grub-mkconfig"]:
                    (target / "boot" / "grub").mkdir(parents=True, exist_ok=True)
                    (target / "boot" / "grub" / "grub.cfg").write_text("menuentry 'KACS OS' {}\n", encoding="utf-8")
                    return (0, "", "")
                return (0, "", "")

            runner = FakeRunner(handler)
            resolved = [
                ResolvedPartition(PartitionRole.ESP, PartitionAction.CREATE, "/dev/sda1", number=1, filesystem="vfat", mountpoint="/boot/efi", uuid="EFI-UUID"),
                ResolvedPartition(PartitionRole.ROOT, PartitionAction.CREATE, "/dev/sda2", number=2, filesystem="ext4", mountpoint="/", uuid="ROOT-UUID"),
            ]
            manager = BootloaderManager(runner, InstallLogger(None), target_root=str(target), theme_source=str(theme))
            with self.assertRaises(Exception) as ctx:
                manager.configure(make_install_config(), resolved, None)
            self.assertIn("NVRAM", str(ctx.exception))


class PartitionerSafetyTests(unittest.TestCase):
    def setUp(self):
        self.disk = make_disk(size_bytes=20 * GIB)
        self.plan = plan_erase_disk(self.disk, firmware=FirmwareMode.UEFI)
        self.config = make_install_config(self.plan)

    def test_apply_plan_requires_valid_permit_without_running_commands(self):
        runner = FakeRunner()
        executor = PartitionExecutor(runner)
        with self.assertRaises(SafetyError):
            executor.apply_plan(self.plan, None)  # type: ignore[arg-type]
        bad_digest = ExecutionPermit("abc", "0" * 64, "/dev/sda")
        with self.assertRaises(SafetyError):
            executor.apply_plan(self.plan, bad_digest)
        wrong_disk = ExecutionPermit("abc", compute_partition_plan_digest(self.plan), "/dev/sdb")
        with self.assertRaises(SafetyError):
            executor.apply_plan(self.plan, wrong_disk)
        self.assertEqual(runner.calls, [])
        permit = ExecutionPermit("abc", compute_partition_plan_digest(self.plan), "/dev/sda")
        modified = PartitionPlan.from_dict(self.plan.to_dict())
        modified.entries[1].size_bytes -= MIB * 4
        with self.assertRaises(SafetyError):
            executor.apply_plan(modified, permit)
        self.assertEqual(runner.calls, [])

    def test_plan_digest_changes_with_plan_and_config(self):
        digest = compute_partition_plan_digest(self.plan)
        changed = PartitionPlan.from_dict(self.plan.to_dict())
        changed.entries[0].label = "OTHER"
        self.assertNotEqual(digest, compute_partition_plan_digest(changed))
        config_digest = compute_plan_digest(self.config)
        self.config.hostname = "another-host"
        self.assertNotEqual(config_digest, compute_plan_digest(self.config))


class EngineSafetyTests(unittest.TestCase):
    def test_engine_rejects_bad_authorization_before_any_command(self):
        disk = make_disk(size_bytes=20 * GIB)
        plan = plan_erase_disk(disk, firmware=FirmwareMode.UEFI)
        config = make_install_config(plan)
        logger = InstallLogger(None)
        runner = FakeRunner(logger=logger)

        class ExplodingDiscovery:
            def discover(self):
                raise AssertionError("discovery must not run before authorization succeeds")

        engine = InstallerEngine(runner, logger, discovery=ExplodingDiscovery())
        bad_auth = Authorization("wrong-digest", "ERASE sda 0000", True)
        result = engine.install(config, bad_auth)
        self.assertFalse(result.success)
        self.assertIn("does not match", result.error)
        self.assertEqual(runner.calls, [])
        self.assertNotIn(config.password, "\n".join(logger.lines))

    def test_engine_rejects_mismatched_mode_and_plan_firmware(self):
        disk = make_disk(size_bytes=20 * GIB)
        plan = plan_erase_disk(disk, firmware=FirmwareMode.UEFI)
        config = make_install_config(plan)
        auth = authorize(config, expected_confirmation_phrase(config))
        logger = InstallLogger(None)
        runner = FakeRunner(logger=logger)
        engine = InstallerEngine(runner, logger, discovery=object())
        config.mode = InstallationMode.MANUAL
        result = engine.install(config, auth)
        self.assertFalse(result.success)
        self.assertIn("mode does not match", result.error)
        self.assertEqual(runner.calls, [])

    def test_engine_rewrites_permit_digest_from_config(self):
        # Sanity: authorization digest is bound to the public config (no password).
        disk = make_disk(size_bytes=20 * GIB)
        plan = plan_erase_disk(disk, firmware=FirmwareMode.UEFI)
        config = make_install_config(plan)
        phrase = expected_confirmation_phrase(config)
        auth = authorize(config, phrase)
        self.assertNotIn(config.password, phrase)
        self.assertEqual(auth.plan_digest, compute_plan_digest(config))
        config.password = "another-valid-password"
        from kacs_installer.model import verify_authorization
        verify_authorization(config, auth)


class VerifyHelpersTests(unittest.TestCase):
    def test_grub_menu_labels(self):
        cfg = """
menuentry 'KACS OS GNU/Linux' --class kacs {
}
submenu 'Advanced options for KACS OS' {
  menuentry "KACS OS, with Linux 7.2" { }
}
menuentry 'Windows Boot Manager (on /dev/sda1)' {
}
"""
        labels = grub_menu_labels(cfg)
        self.assertEqual(len(labels), 4)
        self.assertIn("KACS OS GNU/Linux", labels)
        self.assertIn("Windows Boot Manager (on /dev/sda1)", labels)

    def test_surviving_other_os_excludes_touched(self):
        verifier = InstallVerifier(FakeRunner(), InstallLogger(None), check_mountpoint=False)
        esp = make_part(1, MIB, 512 * MIB, fstype="vfat", is_esp=True)
        win = make_part(2, 513 * MIB, 15 * GIB, fstype="ntfs")
        disk = make_disk(size_bytes=40 * GIB, partitions=[esp, win])
        ores = os_result(windows_os(win.path), esps=[esp])
        plan = PartitionPlan(
            disk_path="/dev/sda", mode=InstallationMode.DUAL_BOOT, firmware=FirmwareMode.UEFI,
            entries=[
                type(plan_erase_disk(disk, firmware=FirmwareMode.UEFI).entries[0])(
                    role=PartitionRole.ESP, action=PartitionAction.REUSE, path=esp.path, number=1,
                    start_bytes=esp.start_bytes, size_bytes=esp.size_bytes, filesystem="vfat",
                ),
                type(plan_erase_disk(disk, firmware=FirmwareMode.UEFI).entries[0])(
                    role=PartitionRole.ROOT, action=PartitionAction.CREATE, start_bytes=15 * GIB + 2 * MIB, size_bytes=8 * GIB,
                    filesystem="ext4",
                ),
                type(plan_erase_disk(disk, firmware=FirmwareMode.UEFI).entries[0])(
                    role=PartitionRole.DATA, action=PartitionAction.PRESERVE, path=win.path, number=2,
                    start_bytes=win.start_bytes, size_bytes=win.size_bytes, filesystem="ntfs",
                ),
            ],
        )
        config = make_install_config(plan, mode=InstallationMode.DUAL_BOOT)
        config.plan = plan
        surviving = verifier._surviving_other_os(config, ores)
        self.assertEqual([o.partition_path for o in surviving], [win.path])
        # If the Windows partition were formatted, it is no longer expected to survive.
        plan.entries[2].action = PartitionAction.FORMAT
        self.assertEqual(verifier._surviving_other_os(config, ores), [])


if __name__ == "__main__":
    unittest.main()
