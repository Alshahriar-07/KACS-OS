"""Base system installation from the live medium or the running live root."""

from __future__ import annotations

import hashlib
import os
import re
import shutil
from pathlib import Path

from .command_runner import CommandRunner
from .errors import CommandError, VerificationError
from .install_log import InstallLogger
from .model import VerificationCheck

SQUASHFS_RELATIVE = Path("live") / "filesystem.squashfs"

RSYNC_EXCLUDES = (
    "/proc/*",
    "/sys/*",
    "/dev/*",
    "/run/*",
    "/tmp/*",
    "/mnt/*",
    "/media/*",
    "/cdrom/*",
    "/live/*",
    "/lib/live/mount/*",
    "/usr/lib/live/mount/*",
    "/var/lib/live/*",
    "/boot/efi/*",
    "/lost+found",
    "/etc/fstab",
    "/etc/machine-id",
    "/etc/hostname",
    "/etc/hosts",
    "/etc/resolv.conf",
    "/etc/kacs-release",
    "/root/.bash_history",
)

REQUIRED_DIRS = {
    "proc": 0o755,
    "sys": 0o755,
    "dev": 0o755,
    "run": 0o755,
    "tmp": 0o1777,
    "boot": 0o755,
    "boot/efi": 0o755,
    "home": 0o755,
    "root": 0o700,
    "mnt": 0o755,
    "media": 0o755,
    "srv": 0o755,
    "opt": 0o755,
    "var/tmp": 0o1777,
}


class BaseInstaller:
    def __init__(
        self,
        runner: CommandRunner,
        logger: InstallLogger | None = None,
        *,
        target_root: str = "/mnt/kacs-target",
        medium_mount: str = "/run/live/medium",
        source_root: str = "/",
    ):
        self.runner = runner
        self.logger = logger
        self.target_root = target_root
        self.medium_mount = medium_mount
        self.source_root = source_root
        self.source_kind = ""
        self.integrity_note = ""

    def _info(self, message: str) -> None:
        if self.logger:
            self.logger.info(message)

    def squashfs_path(self) -> Path | None:
        candidate = Path(self.medium_mount) / SQUASHFS_RELATIVE
        return candidate if candidate.is_file() else None

    def verify_medium_integrity(self) -> tuple[bool, str]:
        """Verify the live squashfs against the medium's sha256sum.txt."""
        squashfs = self.squashfs_path()
        if squashfs is None:
            return False, "No live squashfs on the configured medium"
        manifest = Path(self.medium_mount) / "sha256sum.txt"
        expected = ""
        manifest_name = ""
        for candidate in (manifest, Path(self.medium_mount) / "live" / "sha256sum.txt"):
            if not candidate.is_file():
                continue
            manifest_name = str(candidate)
            try:
                for line in candidate.read_text(encoding="utf-8", errors="replace").splitlines():
                    match = re.match(r"^([0-9a-fA-F]{64})\s+[* ]?(.+)$", line.strip())
                    if not match:
                        continue
                    digest, rel = match.group(1), match.group(2).strip()
                    rel_clean = rel[2:] if rel.startswith("./") else rel
                    rel_clean = rel_clean.lstrip("/")
                    if rel_clean in (
                        "live/filesystem.squashfs",
                        str(SQUASHFS_RELATIVE).replace("\\", "/"),
                    ):
                        expected = digest.lower()
                        break
            except OSError as exc:
                if self.logger:
                    self.logger.warning(f"Could not read integrity manifest {candidate}: {exc}")
            if expected:
                break
        if not expected:
            return (
                False,
                "No sha256sum.txt entry for live/filesystem.squashfs; only squashfs superblock sanity will be checked",
            )
        self._info(f"Verifying live filesystem SHA-256 against {manifest_name}")
        actual = self._sha256(squashfs)
        if actual != expected:
            raise VerificationError(
                f"Live filesystem integrity check FAILED for {squashfs}: "
                f"expected {expected}, got {actual}. The installation was stopped before any copy."
            )
        return True, f"SHA-256 matches {manifest_name}: {expected}"

    @staticmethod
    def _sha256(path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(4 * 1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    def _check_squashfs_superblock(self, squashfs: Path) -> None:
        result = self.runner.run(
            ["unsquashfs", "-s", str(squashfs)], check=False, timeout=120
        )
        if result.returncode != 0:
            raise VerificationError(
                f"Live filesystem image {squashfs} is not a readable squashfs image: "
                f"{(result.stderr or result.stdout).strip()[-400:]}"
            )

    def install(self) -> str:
        """Copy the base system into target_root. Returns source kind."""
        target = Path(self.target_root)
        if not target.is_dir():
            raise CommandError(f"Target mountpoint {self.target_root} does not exist")
        squashfs = self.squashfs_path()
        if squashfs is not None:
            self._check_squashfs_superblock(squashfs)
            manifest_ok, note = self.verify_medium_integrity()
            self.integrity_note = note
            self._info(f"Base install source: {squashfs} ({note})")
            if shutil.which("unsquashfs") is None:
                raise CommandError("unsquashfs is required to install from the live squashfs image")
            result = self.runner.run(
                ["unsquashfs", "-f", "-d", str(target), str(squashfs)],
                check=False,
                timeout=3600,
            )
            if result.returncode != 0:
                tail = (result.stderr or result.stdout).strip()[-1500:]
                raise CommandError(f"Extracting live filesystem failed (exit {result.returncode}): {tail}")
            self.source_kind = "squashfs"
        else:
            rsync = shutil.which("rsync")
            if rsync is None:
                raise CommandError(
                    "No live squashfs image was found and rsync is unavailable for copying the running live root"
                )
            self.integrity_note = (
                "No live squashfs image on the configured medium; copied the running live root with rsync "
                "(medium integrity manifest unavailable in this path)"
            )
            self._info(f"Base install source: running live root {self.source_root} via rsync")
            source = self.source_root if self.source_root.endswith("/") else self.source_root + "/"
            dest = str(target).rstrip("/") + "/"
            args = [rsync, "-aHAX", "--numeric-ids", "--one-file-system"]
            for pattern in RSYNC_EXCLUDES:
                args.append(f"--exclude={pattern}")
            args += [source, dest]
            result = self.runner.run(args, check=False, timeout=3600)
            if result.returncode != 0:
                tail = (result.stderr or result.stdout).strip()[-1500:]
                raise CommandError(f"Copying the live root with rsync failed (exit {result.returncode}): {tail}")
            self.source_kind = "rsync"

        for rel, mode in REQUIRED_DIRS.items():
            path = target / rel
            path.mkdir(parents=True, exist_ok=True)
            try:
                os.chmod(path, mode)
            except OSError:
                pass
        # Basic sanity: an installed root must contain an OS identity and a shell.
        missing = []
        if not (target / "etc" / "os-release").exists():
            missing.append("/etc/os-release")
        if not (target / "bin" / "sh").exists() and not (target / "usr" / "bin" / "sh").exists():
            missing.append("/bin/sh")
        if missing:
            raise VerificationError(
                "Base system extraction did not produce a usable root filesystem (missing "
                + ", ".join(missing)
                + ")"
            )
        return self.source_kind

    def source_summary(self) -> str:
        return (
            f"source={self.source_kind or 'unknown'}; integrity={self.integrity_note or 'not checked'}"
        )
