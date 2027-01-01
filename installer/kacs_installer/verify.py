"""Post-install verification of the target system, bootloader and security invariants."""

from __future__ import annotations

import os
import re
from pathlib import Path

from .bootloader import BootloaderResult
from .command_runner import CommandRunner
from .install_log import InstallLogger
from .model import (
    DetectedOS,
    FirmwareMode,
    InstallConfig,
    OSDetectionResult,
    PartitionAction,
    PartitionRole,
    ResolvedPartition,
    VerificationCheck,
    VerificationReport,
)
from .validation import validate_password, validate_username

MENU_RE = re.compile(r"^\s*(?:menuentry|submenu)\s+['\"]([^'\"]+)['\"]", re.M)


def grub_menu_labels(grub_cfg: str) -> list[str]:
    return [m.group(1) for m in MENU_RE.finditer(grub_cfg or "")]


def _parse_os_release(text: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in text.splitlines():
        if "=" not in line or line.lstrip().startswith("#"):
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


class InstallVerifier:
    def __init__(
        self,
        runner: CommandRunner,
        logger: InstallLogger | None = None,
        *,
        target_root: str = "/mnt/kacs-target",
        check_mountpoint: bool = True,
    ):
        self.runner = runner
        self.logger = logger
        self.target_root = Path(target_root)
        self.check_mountpoint = check_mountpoint

    def _t(self, relative: str) -> Path:
        return self.target_root / relative.lstrip("/")

    def _read(self, relative: str) -> str:
        try:
            return self._t(relative).read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ""

    def _chroot(self, args: list[str], **kwargs):
        kwargs.setdefault("timeout", 60)
        return self.runner.run(["chroot", str(self.target_root), *args], **kwargs)

    def _surviving_other_os(self, config: InstallConfig, os_detection: OSDetectionResult | None) -> list[DetectedOS]:
        if os_detection is None:
            return []
        plan = config.plan
        if plan.wipe_disk:
            return []
        touched: set[str] = set()
        for entry in plan.entries:
            if entry.action in (PartitionAction.FORMAT, PartitionAction.DELETE) and entry.path:
                touched.add(entry.path)
            if entry.action == PartitionAction.CREATE and entry.path:
                touched.add(entry.path)
        other: list[DetectedOS] = []
        for item in os_detection.oses:
            if item.kind not in ("windows", "linux"):
                continue
            if item.partition_path in touched:
                continue
            other.append(item)
        return other

    def verify(
        self,
        config: InstallConfig,
        resolved: list[ResolvedPartition],
        os_detection: OSDetectionResult | None,
        boot_result: BootloaderResult,
        *,
        log_lines: list[str] | None = None,
        source_kind: str = "",
        integrity_note: str = "",
    ) -> VerificationReport:
        checks: list[VerificationCheck] = []

        def add(name: str, ok: bool, detail: str = "") -> None:
            checks.append(VerificationCheck(name=name, ok=bool(ok), detail=detail))

        # 1. Target mount
        mounted = self.target_root.is_dir() and (
            os.path.ismount(self.target_root) if self.check_mountpoint else True
        )
        add("target_root_mounted", mounted, str(self.target_root))

        # 2. Base OS identity
        os_release = _parse_os_release(self._read("/etc/os-release"))
        pretty = os_release.get("PRETTY_NAME", "")
        add("base_os_release", bool(os_release) and bool(pretty or os_release.get("NAME")), pretty or "missing /etc/os-release")

        # 3. fstab
        fstab = self._read("/etc/fstab")
        by_role = {p.role: p for p in resolved}
        fstab_ok = True
        fstab_details: list[str] = []
        root = by_role.get(PartitionRole.ROOT)
        if root is None or not root.uuid or f"UUID={root.uuid}" not in fstab:
            fstab_ok = False
            fstab_details.append("root UUID entry missing")
        if config.firmware == FirmwareMode.UEFI:
            esp = by_role.get(PartitionRole.ESP)
            if esp is None or not esp.uuid or f"UUID={esp.uuid}" not in fstab or "/boot/efi" not in fstab:
                fstab_ok = False
                fstab_details.append("ESP /boot/efi entry missing")
        for role, name in ((PartitionRole.HOME, "/home"), (PartitionRole.SWAP, "swap")):
            part = by_role.get(role)
            if part is not None:
                if not part.uuid or f"UUID={part.uuid}" not in fstab:
                    fstab_ok = False
                    fstab_details.append(f"{name} UUID entry missing")
        add("fstab_uuid_entries", fstab_ok, "; ".join(fstab_details) or "UUID entries present for all planned filesystems")

        # 4. Kernel and initramfs
        boot_dir = self._t("/boot")
        kernels = sorted(p for p in boot_dir.glob("vmlinuz-*") if p.is_file())
        initrds = sorted(p for p in boot_dir.glob("initrd.img-*") if p.is_file())
        add(
            "kernel_and_initramfs",
            bool(kernels) and bool(initrds),
            f"kernels={[p.name for p in kernels]}, initramfs={[p.name for p in initrds]}",
        )

        # 5. User account and password hash
        passwd = self._read("/etc/passwd")
        user_line = next((l for l in passwd.splitlines() if l.startswith(config.username + ":")), "")
        user_ok = bool(user_line)
        user_detail = f"user={config.username}"
        home_dir = self._t(f"/home/{config.username}")
        if user_ok:
            fields = user_line.split(":")
            uid = fields[2] if len(fields) > 2 else ""
            user_ok = uid.isdigit() and int(uid) >= 1000 and home_dir.is_dir()
            user_detail += f", uid={uid}, home_present={home_dir.is_dir()}"
        else:
            user_detail += " missing from /etc/passwd"
        add("user_account_created", user_ok, user_detail)

        shadow = self._read("/etc/shadow")
        hash_ok = False
        for line in shadow.splitlines():
            if line.startswith(config.username + ":"):
                parts = line.split(":")
                hashed = parts[1] if len(parts) > 1 else ""
                hash_ok = bool(hashed) and hashed.startswith("$") and len(hashed) >= 20 and not hashed.startswith("!")
                break
        add("password_hash_set", hash_ok, "shadow entry contains a non-empty password hash" if hash_ok else "missing or locked password hash")

        # 6. sudo membership
        sudo_members: list[str] = []
        for line in self._read("/etc/group").splitlines():
            if line.startswith("sudo:"):
                fields = line.split(":")
                if len(fields) > 3:
                    sudo_members = [m for m in fields[3].split(",") if m]
        add("user_in_sudo_group", config.username in sudo_members, f"sudo members={sudo_members}")

        # 7. Live user removal
        live_remaining = [u for u in ("kali",) if any(l.startswith(u + ":") for l in passwd.splitlines())]
        add("live_user_removed", not live_remaining, "no live-session user accounts remain" if not live_remaining else f"remaining={live_remaining}")

        # 8. Hostname
        hostname = self._read("/etc/hostname").strip()
        hosts = self._read("/etc/hosts")
        add("hostname_configured", hostname == config.hostname and config.hostname in hosts, f"hostname={hostname!r}")

        # 9. Timezone
        tz_value = self._read("/etc/timezone").strip()
        localtime_ok = self._t("/etc/localtime").exists()
        add("timezone_configured", tz_value == config.timezone and localtime_ok, f"timezone={tz_value!r}, localtime_present={localtime_ok}")

        # 10. Locale
        default_locale = self._read("/etc/default/locale")
        add("locale_configured", f"LANG={config.locale}" in default_locale, f"LANG={config.locale}")

        # 11. Keyboard
        keyboard = self._read("/etc/default/keyboard")
        add(
            "keyboard_configured",
            f'XKBLAYOUT="{config.keyboard_layout}"' in keyboard,
            f"layout={config.keyboard_layout}",
        )

        # 12. NetworkManager enablement
        nm_links = [
            self._t("etc/systemd/system/multi-user.target.wants/NetworkManager.service"),
            self._t("etc/systemd/system/graphical.target.wants/NetworkManager.service"),
        ]
        add("network_manager_enabled", any((p.is_symlink() or p.exists()) for p in nm_links), "NetworkManager.service enablement")

        # 13. Bootloader files
        if config.firmware == FirmwareMode.UEFI:
            loader = self._t("/boot/efi/EFI/KACS/grubx64.efi")
            loader_ok = loader.is_file() and loader.stat().st_size > 0
            add("bootloader_files", loader_ok, "/boot/efi/EFI/KACS/grubx64.efi")
        else:
            core_dir = self._t("/boot/grub/i386-pc")
            add(
                "bootloader_files",
                core_dir.is_dir() and boot_result.bootloader == "grub-pc",
                "GRUB i386-pc modules present; install reported success",
            )

        # 14. NVRAM entry
        if config.firmware == FirmwareMode.UEFI:
            probe = self._chroot(["efibootmgr", "-v"], check=False, timeout=30)
            nvram_ok = probe.returncode == 0 and "kacs" in ((probe.stdout or "") + (probe.stderr or "")).lower()
            add("uefi_nvram_entry", nvram_ok and boot_result.nvram_entry, "efibootmgr contains KACS entry" if nvram_ok else "efibootmgr output lacks KACS entry")
        else:
            add("uefi_nvram_entry", True, "not applicable in BIOS mode")

        # 15. GRUB configuration and KACS menu entry
        grub_cfg = self._read("/boot/grub/grub.cfg")
        labels = grub_menu_labels(grub_cfg)
        kacs_entry = any("kacs" in label.lower() for label in labels)
        root_uuid_present = bool(root and root.uuid and root.uuid in grub_cfg)
        add(
            "grub_cfg_kacs_entry",
            bool(grub_cfg) and kacs_entry and root_uuid_present,
            f"KACS menu entry present={kacs_entry}, root UUID referenced={root_uuid_present}",
        )

        # 16. Existing OS boot entries
        expected_other = self._surviving_other_os(config, os_detection)
        if not expected_other:
            add("other_os_boot_entries", True, "no preserved foreign OS requires an os-prober entry")
        else:
            missing: list[str] = []
            for item in expected_other:
                token = re.split(r"[\s(]", item.name.strip())[0].lower()
                if item.kind == "windows":
                    token = "windows"
                if token == "kacs":
                    matches = [l for l in labels if "kacs" in l.lower()]
                    ok = len(matches) >= 2
                elif token in ("linux", "gnu", "debian", "kali"):
                    matches = [l for l in labels if token in l.lower() and "kacs" not in l.lower()]
                    ok = bool(matches) or any(token in l.lower() for l in labels)
                else:
                    ok = any(token in l.lower() for l in labels)
                if not ok:
                    missing.append(f"{item.name} ({item.partition_path})")
            add(
                "other_os_boot_entries",
                not missing,
                "preserved OS entries present in grub.cfg" if not missing else "missing GRUB entries for: " + ", ".join(missing),
            )

        # 17. Install source integrity
        if source_kind == "squashfs":
            add("install_source_integrity", "SHA-256 matches" in integrity_note, integrity_note or "no verification detail")
        elif source_kind == "rsync":
            add("install_source_integrity", True, "rsync fallback used; squashfs manifest not applicable")
        else:
            add("install_source_integrity", False, "install source unknown")

        # 18. Password not present in logs
        if log_lines is None:
            add("password_not_logged", True, "log lines not supplied to verifier")
        else:
            leaked = any(config.password and config.password in line for line in log_lines)
            add("password_not_logged", not leaked, "no plaintext password found in installation log" if not leaked else "PLAINTEXT PASSWORD FOUND IN LOG")

        # 19. Installed identity
        release = self._read("/etc/kacs-release")
        add("installed_identity", 'KACS_OS_STEP="STEP 04 installed system"' in release, "/etc/kacs-release installed marker")

        return VerificationReport(checks=checks)
