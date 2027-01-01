"""Exception hierarchy for the KACS OS installer."""

from __future__ import annotations


class InstallerError(Exception):
    """Base class for all installer failures."""


class ValidationError(InstallerError):
    """User input or installation configuration is invalid."""


class SafetyError(InstallerError):
    """A destructive or unsafe operation was refused."""


class CommandError(InstallerError):
    """An external command failed."""

    def __init__(self, message: str, result=None):
        super().__init__(message)
        self.result = result


class CancelledError(InstallerError):
    """The installation was cancelled at a safe boundary."""


class VerificationError(InstallerError):
    """Post-install verification failed."""

    def __init__(self, message: str, report=None):
        super().__init__(message)
        self.report = report


class BootloaderError(InstallerError):
    """Bootloader installation or configuration failed."""


class DiscoveryError(InstallerError):
    """Disk, live-source or existing-OS discovery failed."""
