"""KACS OS STEP 03 USB & Storage Management subsystem.

Standard-library-only modules. import never runs probes, mounts, or writes.
"""

from .config import PersistenceLayoutConfig, parse_capacity_text
from .detection import StorageDetector
from .fs_safety import UnsafeFilesystemChecker, filesystem_compatibility
from .host_access import (
    HostAccessManager,
    WORKSPACE_DIRS,
    WORKSPACE_DIR_NAME,
    create_workspace,
    validate_workspace_path,
)
from .installer_readiness import discover_install_targets, summarize_targets
from .models import (
    DeviceKind,
    FilesystemSafety,
    HostAccessMode,
    HostPermission,
    InstallTarget,
    LayoutValidation,
    MountDecision,
    Partition,
    PersistenceInfo,
    PersistenceStatus,
    StorageDevice,
    StorageHealth,
    StorageMode,
    StorageSnapshot,
)
from .operations import SafeRemovalResult, StorageOperations
from .persistence import (
    KACS_PERSISTENT_PATHS,
    parse_persistence_conf,
    render_persistence_conf,
    validate_persistence_partition,
)
from .safety import (
    ConfirmationRequired,
    DestructiveOperationBlocked,
    DestructiveOperationGuard,
    LiveMediumProtected,
    OperationFailed,
    PermissionDenied,
    ProbeError,
    SAFE_REMOVE_PHRASE,
    StorageError,
    UnsafeFilesystemError,
    WORKSPACE_PHRASE,
)
from .service import StorageService

__all__ = [
    "ConfirmationRequired",
    "DestructiveOperationBlocked",
    "DestructiveOperationGuard",
    "DeviceKind",
    "FilesystemSafety",
    "HostAccessManager",
    "HostAccessMode",
    "HostPermission",
    "InstallTarget",
    "KACS_PERSISTENT_PATHS",
    "LayoutValidation",
    "LiveMediumProtected",
    "MountDecision",
    "OperationFailed",
    "Partition",
    "PersistenceInfo",
    "PersistenceLayoutConfig",
    "PersistenceStatus",
    "PermissionDenied",
    "ProbeError",
    "SAFE_REMOVE_PHRASE",
    "SafeRemovalResult",
    "StorageDetector",
    "StorageDevice",
    "StorageError",
    "StorageHealth",
    "StorageMode",
    "StorageOperations",
    "StorageService",
    "StorageSnapshot",
    "UnsafeFilesystemChecker",
    "UnsafeFilesystemError",
    "WORKSPACE_DIRS",
    "WORKSPACE_DIR_NAME",
    "WORKSPACE_PHRASE",
    "create_workspace",
    "discover_install_targets",
    "filesystem_compatibility",
    "parse_capacity_text",
    "parse_persistence_conf",
    "render_persistence_conf",
    "summarize_targets",
    "validate_persistence_partition",
    "validate_workspace_path",
]
