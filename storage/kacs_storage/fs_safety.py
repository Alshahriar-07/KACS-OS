"""Filesystem compatibility and unsafe-mount checks.

Writable workspace access fails closed when filesystem state cannot be verified.
NTFS hibernation/dirty-volume detection uses ntfsinfo when available. No repair
or hibernation file removal is ever attempted.
"""

from __future__ import annotations

from .models import FilesystemSafety
from .runner import CommandRunner, SubprocessRunner

READABLE_FSTYPES = {
    "ext2", "ext3", "ext4", "xfs", "btrfs", "f2fs", "vfat", "fat32",
    "exfat", "ntfs", "ntfs3", "fuseblk", "iso9660", "udf", "squashfs",
}
WRITABLE_WORKSPACE_FSTYPES = {"ext4", "xfs", "btrfs", "f2fs", "vfat", "exfat", "ntfs", "ntfs3"}
NTFS_FSTYPES = {"ntfs", "ntfs3", "fuseblk"}


def filesystem_compatibility(fstype: str) -> dict:
    fs = (fstype or "").strip().lower()
    return {
        "fstype": fs,
        "readable": fs in READABLE_FSTYPES if fs else False,
        "workspace_writable": fs in WRITABLE_WORKSPACE_FSTYPES,
        "known": bool(fs),
    }


class UnsafeFilesystemChecker:
    """Conservative filesystem safety probe used before any writable mount."""

    def __init__(self, runner: CommandRunner | None = None):
        self.runner = runner or SubprocessRunner()

    def check(self, device_path: str, fstype: str) -> FilesystemSafety:
        fs = (fstype or "").strip().lower()
        if not fs:
            return FilesystemSafety(False, "unknown", ["Filesystem type is unknown."])
        if fs not in READABLE_FSTYPES:
            return FilesystemSafety(False, "unsupported", [f"Filesystem {fs} is not in the supported list."])
        if fs in NTFS_FSTYPES:
            result = self.runner.run(["ntfsinfo", "-m", device_path], timeout=10.0)
            if result.returncode == 127:
                return FilesystemSafety(
                    False,
                    "unknown",
                    ["ntfsinfo is unavailable; cannot verify NTFS hibernation/dirty state (fail-closed: read-only)."],
                )
            if result.returncode != 0:
                detail = (result.stderr or result.stdout).strip() or f"exit code {result.returncode}"
                return FilesystemSafety(
                    False,
                    "unknown",
                    [f"Could not verify NTFS state ({detail}); fail-closed: read-only."],
                )
            output = f"{result.stdout}\n{result.stderr}".lower()
            if "hibernat" in output:
                return FilesystemSafety(False, "hibernated", ["NTFS volume appears hibernated (Windows fast startup). Keep read-only."])
            if "dirty" in output or "unclean" in output:
                return FilesystemSafety(False, "dirty", ["NTFS volume is marked dirty/unclean. Keep read-only."])
            return FilesystemSafety(True, "safe", [])
        if fs not in WRITABLE_WORKSPACE_FSTYPES:
            return FilesystemSafety(False, "read_only", [f"Filesystem {fs} is supported for read-only mounts only."])
        return FilesystemSafety(True, "safe", [])
