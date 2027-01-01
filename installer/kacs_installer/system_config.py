"""Configure the installed target: users, hostname, locale, timezone, keyboard, network, fstab."""

from __future__ import annotations

import os
import re
import secrets
import shutil
import time
from pathlib import Path

from .command_runner import CommandRunner
from .errors import CommandError, ValidationError
from .install_log import InstallLogger
from .model import InstallConfig, PartitionRole, ResolvedPartition
from .validation import validate_timezone

LIVE_USERS_TO_REMOVE = ("kali",)
USER_GROUPS = ("sudo", "audio", "video", "plugdev", "netdev")
ZONEINFO_ROOT = Path("/usr/share/zoneinfo")
HOSTS_TEMPLATE = """127.0.0.1\tlocalhost
127.0.1.1\t{hostname}
::1\t\tlocalhost ip6-localhost ip6-loopback
ff02::1\t\tip6-allnodes
ff02::2\t\tip6-allrouters
"""


class SystemConfigurator:
    def __init__(
        self,
        runner: CommandRunner,
        logger: InstallLogger | None = None,
        *,
        target_root: str = "/mnt/kacs-target",
        live_root: str = "/",
    ):
        self.runner = runner
        self.logger = logger
        self.target_root = Path(target_root)
        self.live_root = Path(live_root)

    # ------------------------------------------------------------------ helpers
    def _log(self, message: str) -> None:
        if self.logger:
            self.logger.info(message)

    def _warn(self, message: str) -> None:
        if self.logger:
            self.logger.warning(message)

    def _t(self, relative: str) -> Path:
        return self.target_root / relative.lstrip("/")

    def _write(self, relative: str, content: str, mode: int = 0o644) -> None:
        path = self._t(relative)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        try:
            os.chmod(path, mode)
        except OSError:
            pass

    def _read(self, relative: str) -> str:
        path = self._t(relative)
        try:
            return path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ""

    def chroot(self, args: list[str], **kwargs):
        env = {"DEBIAN_FRONTEND": "noninteractive", "LC_ALL": "C", "LANG": "C"}
        if kwargs.get("env"):
            env.update(kwargs.pop("env"))
        kwargs.setdefault("timeout", 600)
        return self.runner.run(["chroot", str(self.target_root), *args], env=env, **kwargs)

    def _group_names(self) -> set[str]:
        names: set[str] = set()
        for line in self._read("/etc/group").splitlines():
            if ":" in line:
                names.add(line.split(":", 1)[0])
        return names

    def _passwd_has_user(self, username: str) -> bool:
        for line in self._read("/etc/passwd").splitlines():
            if line.startswith(username + ":"):
                return True
        return False

    # ------------------------------------------------------------------ users
    def remove_live_users(self) -> None:
        for live_user in LIVE_USERS_TO_REMOVE:
            if not self._passwd_has_user(live_user):
                continue
            self._log(f"Removing upstream live-session user '{live_user}' from the installed system")
            self.chroot(["userdel", "-f", "-r", live_user], check=False, timeout=120)
            if self._passwd_has_user(live_user):
                # Fallback: remove the account without touching files, then
                # verify the passwd entry is gone.  Refuse to continue otherwise.
                self.chroot(["userdel", "-f", live_user], check=False, timeout=120)
            if self._passwd_has_user(live_user):
                raise CommandError(f"Could not remove live-session user '{live_user}' from the target")
        # Remove any live-session sudoers fragment if one exists.
        for path in self._t("/etc/sudoers.d").glob("*"):
            try:
                if path.is_file() and "live" in path.name.lower():
                    path.unlink()
                    self._log(f"Removed live sudoers fragment {path.name}")
            except OSError:
                pass

    def create_user(self, username: str, full_name: str, password: str) -> None:
        if self.logger:
            self.logger.register_secret(password)
        self.remove_live_users()
        if self._passwd_has_user(username):
            raise CommandError(f"User '{username}' already exists in the target system")
        groups = sorted(set(USER_GROUPS) & self._group_names())
        if "sudo" not in groups:
            raise CommandError("Target system has no 'sudo' group; cannot grant administrator rights safely")
        self._log(f"Creating user account '{username}'")
        args = [
            "useradd", "-m", "-s", "/bin/bash",
            "-c", full_name or username,
            username,
        ]
        self.chroot(args, check=True, timeout=120)
        self.chroot(["usermod", "-aG", ",".join(groups), username], check=True, timeout=60)
        # Send the password through stdin only.  It is never placed in argv,
        # environment variables, config files, or log output.
        try:
            self.chroot(
                ["chpasswd"],
                input_text=f"{username}:{password}\n",
                redact_values=(password,),
                check=True,
                timeout=120,
            )
        except Exception:
            self.logger and self.logger.error(f"Failed to set password for '{username}' (value not logged)")
            raise
        if not self._shadow_has_password(username):
            raise CommandError(f"Password hash for '{username}' is missing after chpasswd")
        self._log(f"User '{username}' created and added to groups: {', '.join(groups)}")

    def _shadow_has_password(self, username: str) -> bool:
        for line in self._read("/etc/shadow").splitlines():
            if not line.startswith(username + ":"):
                continue
            fields = line.split(":")
            if len(fields) < 2:
                return False
            hashed = fields[1]
            return bool(hashed) and hashed not in ("!", "*", "!!", "!*") and not hashed.startswith("!")
        return False

    # ------------------------------------------------------------------ system
    def configure_system(self, config: InstallConfig, resolved: list[ResolvedPartition]) -> None:
        self._configure_hostname(config.hostname)
        self._configure_timezone(config.timezone)
        self._configure_keyboard(config.keyboard_layout, config.keyboard_variant)
        self._configure_locale(config.locale)
        self._configure_network(config)
        self._configure_machine_id()
        self._write_fstab(resolved)
        self._write_release(config)
        self._cleanup_target()
        self._log("Base system configuration written")

    def _configure_hostname(self, hostname: str) -> None:
        self._write("/etc/hostname", hostname + "\n")
        self._write("/etc/hosts", HOSTS_TEMPLATE.format(hostname=hostname))
        self._log(f"Hostname set to {hostname}")

    def _configure_timezone(self, timezone: str) -> None:
        validate_timezone(timezone)
        source = ZONEINFO_ROOT / timezone
        if not source.is_file():
            raise ValidationError(f"Timezone data for {timezone} is not available on this system")
        target = self._t("/etc/localtime")
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.is_symlink() or target.exists():
            try:
                target.unlink()
            except OSError:
                pass
        shutil.copyfile(source, target)
        try:
            os.chmod(target, 0o644)
        except OSError:
            pass
        self._write("/etc/timezone", timezone + "\n")
        self._log(f"Timezone set to {timezone}")

    def _configure_keyboard(self, layout: str, variant: str) -> None:
        content = (
            '# KEYBOARD CONFIGURATION FILE - generated by KACS OS installer\n'
            'XKBMODEL="pc105"\n'
            f'XKBLAYOUT="{layout}"\n'
            f'XKBVARIANT="{variant}"\n'
            'XKBOPTIONS=""\n'
            'BACKSPACE="guess"\n'
        )
        self._write("/etc/default/keyboard", content)
        self.chroot(["setupcon", "--save-only"], check=False, timeout=60)
        self._log(f"Keyboard layout set to {layout}{('/' + variant) if variant else ''}")

    def _configure_locale(self, locale: str) -> None:
        path = self._t("/etc/locale.gen")
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines() if path.exists() else []
        found = False
        out: list[str] = []
        for line in lines:
            stripped = line.strip()
            if stripped.startswith("#"):
                candidate = stripped.lstrip("#").strip()
            else:
                candidate = stripped
            token = candidate.split()[0] if candidate.split() else ""
            if token == locale:
                out.append(f"{locale} UTF-8")
                found = True
            else:
                out.append(line)
        if not found:
            out.append(f"{locale} UTF-8")
        self._write("/etc/locale.gen", "\n".join(out) + "\n")
        self.chroot(["locale-gen"], check=True, timeout=600)
        self._write("/etc/default/locale", f"LANG={locale}\n")
        self._log(f"Locale set to {locale}")

    def _configure_network(self, config: InstallConfig) -> None:
        copied = 0
        if config.persist_network:
            source_dir = self.live_root / "etc" / "NetworkManager" / "system-connections"
            target_dir = self._t("/etc/NetworkManager/system-connections")
            if source_dir.is_dir():
                target_dir.mkdir(parents=True, exist_ok=True)
                for item in sorted(source_dir.iterdir()):
                    if not item.is_file() or item.is_symlink():
                        continue
                    if item.name.startswith("kacs-") or item.suffix not in (".nmconnection",):
                        continue
                    destination = target_dir / item.name
                    shutil.copyfile(item, destination)
                    os.chmod(destination, 0o600)
                    if hasattr(os, "chown"):
                        try:
                            os.chown(destination, 0, 0)
                        except OSError:
                            pass
                    copied += 1
            if copied:
                self._log(f"Preserved {copied} live NetworkManager connection profile(s) (mode 0600)")
            else:
                self._log("No live NetworkManager connection profiles were available to preserve")
        result = self.chroot(["systemctl", "enable", "NetworkManager.service"], check=False, timeout=60)
        if result.returncode != 0:
            self._warn("systemctl enable NetworkManager.service failed; creating enablement symlink directly")
            wants = self._t("/etc/systemd/system/multi-user.target.wants")
            wants.mkdir(parents=True, exist_ok=True)
            service = self._t("/lib/systemd/system/NetworkManager.service")
            if not service.exists():
                service = self._t("/usr/lib/systemd/system/NetworkManager.service")
            link = wants / "NetworkManager.service"
            if service.exists() and not link.exists():
                try:
                    link.symlink_to("/lib/systemd/system/NetworkManager.service")
                except OSError:
                    try:
                        link.symlink_to("/usr/lib/systemd/system/NetworkManager.service")
                    except OSError:
                        self._warn("Could not enable NetworkManager.service automatically")

    def _configure_machine_id(self) -> None:
        path = self._t("/etc/machine-id")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("", encoding="utf-8")
        self.chroot(["systemd-machine-id-setup"], check=False, timeout=60)
        try:
            if not path.read_text(encoding="utf-8").strip():
                path.write_text(secrets.token_hex(16) + "\n", encoding="utf-8")
        except OSError:
            pass

    def _write_fstab(self, resolved: list[ResolvedPartition]) -> None:
        by_role = {p.role: p for p in resolved}
        lines = ["# /etc/fstab - generated by the KACS OS installer"]
        root = by_role.get(PartitionRole.ROOT)
        if root is None or not root.uuid:
            raise CommandError("Cannot write /etc/fstab: root partition UUID is missing")
        root_fs = root.filesystem or "ext4"
        root_pass = 1 if root_fs.startswith("ext") else 0
        lines.append(f"UUID={root.uuid}\t/\t{root_fs}\tdefaults\t0\t{root_pass}")
        esp = by_role.get(PartitionRole.ESP)
        if esp is not None:
            if not esp.uuid:
                raise CommandError("Cannot write /etc/fstab: EFI System Partition UUID is missing")
            lines.append(f"UUID={esp.uuid}\t/boot/efi\tvfat\tumask=0077\t0\t1")
        home = by_role.get(PartitionRole.HOME)
        if home is not None:
            if not home.uuid:
                raise CommandError("Cannot write /etc/fstab: /home partition UUID is missing")
            home_fs = home.filesystem or "ext4"
            home_pass = 2 if home_fs.startswith("ext") else 0
            lines.append(f"UUID={home.uuid}\t/home\t{home_fs}\tdefaults\t0\t{home_pass}")
        swap = by_role.get(PartitionRole.SWAP)
        if swap is not None:
            if not swap.uuid:
                raise CommandError("Cannot write /etc/fstab: swap partition UUID is missing")
            lines.append(f"UUID={swap.uuid}\tnone\tswap\tsw\t0\t0")
        self._write("/etc/fstab", "\n".join(lines) + "\n")
        self._log("Wrote /etc/fstab with UUID-based root, ESP, home and swap entries")

    def _write_release(self, config: InstallConfig) -> None:
        stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        content = (
            'KACS_OS_NAME="KACS OS"\n'
            'KACS_OS_BASE="Kali Linux 2026.4 (kali-last-snapshot)"\n'
            'KACS_OS_STEP="STEP 04 installed system"\n'
            f'KACS_OS_VERSION="{config.version}"\n'
            f'KACS_OS_INSTALLED_UTC="{stamp}"\n'
            'KACS_OS_LIMITATIONS="Secure Boot unsupported; physical hardware not validated"\n'
        )
        self._write("/etc/kacs-release", content)
        self._write("/etc/issue", "KACS OS \\n \\l\n\n")
        self._write("/etc/issue.net", "KACS OS\n")

    def _cleanup_target(self) -> None:
        for relative in (
            "etc/live/config.conf.d",
            "var/lib/live",
            "lib/live/mount",
            "cdrom",
            "live",
        ):
            path = self._t(relative)
            if path.is_symlink() or path.is_file():
                try:
                    path.unlink()
                except OSError:
                    pass
            elif path.is_dir():
                # Only remove live-session runtime directories, never generic
                # system directories; these paths are live-boot specific.
                try:
                    shutil.rmtree(path)
                except OSError:
                    pass
        # Remove shell history from the live session if copied via rsync.
        for history in ("root/.bash_history", "root/.zsh_history"):
            try:
                self._t(history).unlink()
            except OSError:
                pass
