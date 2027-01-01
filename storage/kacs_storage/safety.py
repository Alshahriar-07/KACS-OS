"""Safety guards for STEP 03 storage operations.

Destructive storage operations are intentionally not implemented in STEP 03.
Every explicit mutation requires an explicit confirmation flag; installer
partitioning and formatting belong to STEP 04.
"""

from __future__ import annotations

from enum import Enum


class StorageError(Exception):
    code = "STORAGE_ERROR"

    def __init__(self, message: str, *, details: dict | None = None):
        super().__init__(message)
        self.message = message
        self.details = details or {}

    def to_dict(self) -> dict:
        return {"code": self.code, "message": self.message, "details": self.details}


class ProbeError(StorageError):
    code = "STORAGE_PROBE_ERROR"


class OperationFailed(StorageError):
    code = "STORAGE_OPERATION_FAILED"


class ConfirmationRequired(StorageError):
    code = "STORAGE_CONFIRMATION_REQUIRED"


class PermissionDenied(StorageError):
    code = "STORAGE_PERMISSION_DENIED"


class UnsafeFilesystemError(StorageError):
    code = "STORAGE_UNSAFE_FILESYSTEM"


class DestructiveOperationBlocked(StorageError):
    code = "STORAGE_DESTRUCTIVE_OPERATION_BLOCKED"


class LiveMediumProtected(StorageError):
    code = "STORAGE_LIVE_MEDIUM_PROTECTED"


WORKSPACE_PHRASE = "ENABLE KACS WORKSPACE"
SAFE_REMOVE_PHRASE = "SAFE REMOVE"


def require_confirmation(confirm: bool, action: str) -> None:
    if confirm is not True:
        raise ConfirmationRequired(
            f"{action} requires explicit confirmation (use --confirm after reviewing the target).",
            details={"action": action},
        )


def require_phrase(phrase: str | None, expected: str, action: str) -> None:
    if phrase != expected:
        raise ConfirmationRequired(
            f"{action} requires the exact confirmation phrase: {expected}",
            details={"action": action},
        )


class DestructiveOperationGuard:
    """STEP 03 never performs formatting, partitioning, resizing, overwriting
    existing systems, or bootloader modification. These methods exist only to
    reject accidental or future calls explicitly.
    """

    BLOCKED_ACTIONS = (
        "format",
        "resize_partition",
        "create_partition",
        "delete_partition",
        "overwrite_disk",
        "modify_bootloader",
        "erase_disk",
    )

    def _block(self, action: str) -> None:
        raise DestructiveOperationBlocked(
            f"Destructive operation '{action}' is not implemented in STEP 03. "
            "Partitioning/formatting is reserved for the STEP 04 installer with explicit user confirmation.",
            details={"action": action, "step": "03"},
        )

    def format(self, *args, **kwargs):  # pragma: no cover - always raises
        self._block("format")

    def resize_partition(self, *args, **kwargs):  # pragma: no cover
        self._block("resize_partition")

    def create_partition(self, *args, **kwargs):  # pragma: no cover
        self._block("create_partition")

    def delete_partition(self, *args, **kwargs):  # pragma: no cover
        self._block("delete_partition")

    def overwrite_disk(self, *args, **kwargs):  # pragma: no cover
        self._block("overwrite_disk")

    def modify_bootloader(self, *args, **kwargs):  # pragma: no cover
        self._block("modify_bootloader")

    def erase_disk(self, *args, **kwargs):  # pragma: no cover
        self._block("erase_disk")


def targets_running_medium(target_path: str, running_medium_path: str) -> bool:
    """Return True if target is the running live medium or a mount/device containing it."""
    if not running_medium_path:
        return False
    target = target_path.rstrip("/") or "/"
    running = running_medium_path.rstrip("/") or "/"
    if target == running or running.startswith(target + "/"):
        return True
    # Device -> partition relationship: /dev/sdb -> /dev/sdb1, /dev/nvme0n1 -> /dev/nvme0n1p1
    if running.startswith(target) and len(running) > len(target):
        rest = running[len(target):]
        if rest[0].isdigit() or (rest[0] == "p" and len(rest) > 1 and rest[1].isdigit()):
            return True
    return False


def protect_running_live_medium(partition_or_device_path: str, running_medium_path: str, action: str) -> None:
    """Refuse operations that target the running live medium when it can be identified."""
    if targets_running_medium(partition_or_device_path, running_medium_path):
        raise LiveMediumProtected(
            f"Refusing to {action}: {partition_or_device_path} is the running live medium.",
            details={"path": partition_or_device_path, "running_medium": running_medium_path, "action": action},
        )
