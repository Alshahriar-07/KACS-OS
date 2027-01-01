"""Mount management for the installation target and chroot bind mounts."""

from __future__ import annotations

import os
import time

from .command_runner import CommandRunner
from .errors import CommandError
from .install_log import InstallLogger
from .model import PartitionRole, ResolvedPartition

DEFAULT_TARGET_ROOT = "/mnt/kacs-target"


class TargetMounts:
    """Mount target filesystems and clean them up in reverse order."""

    def __init__(
        self,
        runner: CommandRunner,
        logger: InstallLogger | None = None,
        target_root: str = DEFAULT_TARGET_ROOT,
    ):
        self.runner = runner
        self.logger = logger
        self.target_root = target_root.rstrip("/") or "/"
        self.regular_mounts: list[str] = []
        self.bind_mounts: list[str] = []

    def _log(self, message: str) -> None:
        if self.logger:
            self.logger.info(message)

    def mount(
        self,
        source: str,
        target: str,
        *,
        fstype: str | None = None,
        options: str | None = None,
        read_only: bool = False,
        label: str = "",
    ) -> None:
        os.makedirs(target, exist_ok=True)
        args = ["mount"]
        if read_only:
            args.append("-o")
            opts = "ro"
            if options:
                opts += "," + options
            args.append(opts)
        elif options:
            args += ["-o", options]
        if fstype:
            args += ["-t", fstype]
        args += [source, target]
        self._log(f"Mounting {label or source} at {target}")
        self.runner.run(args, check=True, timeout=120)
        self.regular_mounts.append(target)

    def mount_target(self, resolved: list[ResolvedPartition]) -> None:
        by_role: dict[PartitionRole, ResolvedPartition] = {}
        for part in resolved:
            if part.role in by_role:
                raise CommandError(f"Duplicate resolved partition for {part.role.value}")
            by_role[part.role] = part
        root = by_role.get(PartitionRole.ROOT)
        if root is None:
            raise CommandError("No root partition available to mount")
        if not os.path.ismount(self.target_root):
            self.mount(root.path, self.target_root, options="defaults", label="root filesystem")
        else:
            # The engine creates a private mountpoint; a pre-existing mount is
            # treated as unsafe because it may contain unrelated data.
            raise CommandError(
                f"Target mountpoint {self.target_root} is already a mountpoint; refusing to continue"
            )
        home = by_role.get(PartitionRole.HOME)
        if home is not None:
            self.mount(
                home.path,
                os.path.join(self.target_root, "home"),
                options="defaults",
                label="/home filesystem",
            )
        esp = by_role.get(PartitionRole.ESP)
        if esp is not None:
            self.mount(
                esp.path,
                os.path.join(self.target_root, "boot", "efi"),
                fstype="vfat",
                options="umask=0077",
                label="EFI System Partition",
            )

    def bind_for_chroot(self) -> None:
        """Expose virtual filesystems inside the target for chroot tools."""
        base = self.target_root
        for name in ("dev", "proc", "sys", "run"):
            host = f"/{name}"
            target = os.path.join(base, name)
            if not os.path.exists(host):
                continue
            os.makedirs(target, exist_ok=True)
            if name == "proc":
                args = ["mount", "--bind", host, target]
            else:
                # Recursive bind includes /sys/firmware/efi/efivars on UEFI
                # systems, which grub-install/efibootmgr require in the chroot.
                args = ["mount", "--rbind", host, target]
            self._log(f"Bind-mounting {host} into target {target}")
            self.runner.run(args, check=True, timeout=60)
            self.bind_mounts.append(target)

    def unmount_binds(self) -> list[str]:
        errors: list[str] = []
        failed: list[str] = []
        for target in reversed(self.bind_mounts):
            ok = False
            for _ in range(4):
                result = self.runner.run(["umount", "-R", target], check=False, timeout=120)
                if result.returncode == 0:
                    ok = True
                    break
                # Recursive unmount may fail on the second pass after children
                # were already detached; treat "not mounted" as success.
                if "not mounted" in (result.stderr or "").lower():
                    ok = True
                    break
                time.sleep(0.5)
            if not ok:
                errors.append(f"Could not unmount chroot bind mount {target}")
                failed.append(target)
        self.bind_mounts = list(reversed(failed))
        return errors

    def unmount_target(self) -> list[str]:
        errors: list[str] = []
        failed: list[str] = []
        for target in reversed(self.regular_mounts):
            ok = False
            for _ in range(5):
                result = self.runner.run(["umount", target], check=False, timeout=120)
                if result.returncode == 0:
                    ok = True
                    break
                if "not mounted" in (result.stderr or "").lower():
                    ok = True
                    break
                time.sleep(0.7)
            if not ok:
                errors.append(f"Could not unmount {target}; close any open files and unmount manually")
                failed.append(target)
        self.regular_mounts = list(reversed(failed))
        return errors

    def cleanup(self) -> list[str]:
        """Unmount bind mounts first, then target mounts. Returns error strings."""
        errors = self.unmount_binds()
        errors.extend(self.unmount_target())
        return errors
