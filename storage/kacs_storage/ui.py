"""Terminal UI rendering for the KACS OS storage interface.

Follows the existing KACS terminal language (plain text, compact panels, no
external dependencies). Desktop integration can reuse the same service data.
"""

from __future__ import annotations

from .models import (
    DeviceKind,
    HostAccessMode,
    HostPermission,
    InstallTarget,
    LayoutValidation,
    StorageDevice,
    StorageHealth,
    StorageMode,
    StorageSnapshot,
)

BAR = "=" * 64
SUB = "-" * 64

MODE_LABELS = {
    StorageMode.LIVE_TEMPORARY: "LIVE USB - TEMPORARY SESSION",
    StorageMode.LIVE_PERSISTENT: "LIVE USB - PERSISTENT SESSION",
    StorageMode.INSTALLED: "FULL INSTALLATION",
    StorageMode.UNKNOWN: "UNKNOWN STORAGE MODE",
}

KIND_LABELS = {
    DeviceKind.LIVE_USB: "Live USB",
    DeviceKind.PERSISTENT_USB: "Persistent USB",
    DeviceKind.LIVE_MEDIUM: "Live medium",
    DeviceKind.INSTALLED_OS_DISK: "Installed OS disk",
    DeviceKind.HOST_STORAGE: "Host/internal storage",
    DeviceKind.EXTERNAL_STORAGE: "External storage",
    DeviceKind.OTHER: "Other",
}

HOST_MODE_LABELS = {
    HostAccessMode.USB_ONLY: "USB Only Mode (default)",
    HostAccessMode.SAFE_READ: "Safe Host Access - read-only",
    HostAccessMode.WORKSPACE: "KACS Workspace - approved directory only",
}


def format_bytes(value: int | None) -> str:
    if value is None:
        return "n/a"
    amount = float(value)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(amount) < 1000 or unit == "TB":
            if unit == "B":
                return f"{int(amount)} B"
            return f"{amount:.1f} {unit}"
        amount /= 1000.0
    return f"{amount:.1f} TB"


def _short(text: str, width: int) -> str:
    if len(text) <= width:
        return text
    return text[: max(0, width - 3)] + "..."


def render_header(title: str = "STORAGE") -> list[str]:
    return [BAR, f"KACS OS  //  {title}", BAR]


def render_overview(snapshot: StorageSnapshot) -> str:
    lines = render_header()
    lines.append(f"Mode            : {MODE_LABELS.get(snapshot.mode, snapshot.mode.value)}")
    lines.append(f"Root filesystem : {snapshot.root_mount or 'n/a'} ({snapshot.root_fstype or 'n/a'})")
    lines.append(f"Live medium     : {snapshot.running_medium_path or 'n/a'}")
    if snapshot.mode == StorageMode.LIVE_TEMPORARY:
        lines.append("Temporary store : session changes are discarded on reboot (no active persistence)")
    elif snapshot.mode == StorageMode.LIVE_PERSISTENT:
        lines.append("Persistent store: active; critical settings are preserved across reboot")
    elif snapshot.mode == StorageMode.INSTALLED:
        lines.append("Installed store : normal Linux filesystem; live persistence is not used")
    lines.append("")

    persistence = snapshot.persistence
    lines.append("PERSISTENCE")
    lines.append(f"  Status : {persistence.status.value}" + (" (active)" if persistence.active else ""))
    if persistence.partition_path:
        lines.append(f"  Device : {persistence.partition_path}" + (f"  label={persistence.label}" if persistence.label else ""))
    if persistence.encrypted:
        lines.append(f"  Encrypted : yes" + (" (locked; unlock required)" if persistence.unlock_required else ""))
    if persistence.paths:
        lines.append("  Preserved paths: " + ", ".join(persistence.paths))
    if persistence.message:
        lines.append(f"  Note   : {persistence.message}")
    lines.append("")

    permission = snapshot.host_permission
    lines.append("HOST STORAGE PERMISSION")
    lines.append(f"  Mode   : {HOST_MODE_LABELS.get(permission.mode, permission.mode.value)}")
    lines.append(f"  Devices: {', '.join(permission.device_paths) if permission.device_paths else 'none (host storage not mounted)'}")
    if permission.approved_at:
        lines.append(f"  Granted: {permission.approved_at}")
    lines.append("")

    lines.append("STORAGE DEVICES")
    lines.append(f"  {'DEVICE':<10} {'ROLE':<24} {'SIZE':>9} {'FREE':>9} {'TRAN':<5} MODEL")
    if not snapshot.devices:
        lines.append("  (no block devices detected)")
    for device in snapshot.devices:
        lines.append(
            f"  {device.path:<10} {_short(KIND_LABELS.get(device.kind, device.kind.value), 24):<24} "
            f"{format_bytes(device.size_bytes):>9} {format_bytes(device.free_bytes):>9} "
            f"{device.transport or '-':<5} {_short(device.model or '-', 24)}"
        )
        for part in device.partitions:
            flags: list[str] = []
            if part.mountpoint:
                flags.append(f"mounted {part.mountpoint}")
            if part.is_running_medium:
                flags.append("RUNNING LIVE - protected")
            if part.contains_os:
                flags.append("existing OS")
            if part.is_persistence:
                flags.append("persistence")
            if part.encrypted:
                flags.append("encrypted")
            detail = f"    {part.path:<12} {part.fstype or 'raw':<9} {format_bytes(part.size_bytes):>9}"
            if part.label:
                detail += f"  label={part.label}"
            if flags:
                detail += "  [" + ", ".join(flags) + "]"
            lines.append(detail)
    if snapshot.warnings:
        lines.append("")
        lines.append("NOTICES")
        for warning in snapshot.warnings:
            lines.append(f"  ! {warning}")
    lines.append(BAR)
    return "\n".join(lines)


def render_persistence(snapshot: StorageSnapshot) -> str:
    p = snapshot.persistence
    lines = render_header("LIVE PERSISTENCE")
    lines.append(f"Storage mode : {MODE_LABELS.get(snapshot.mode, snapshot.mode.value)}")
    lines.append(f"Status       : {p.status.value}")
    lines.append(f"Requested    : {'yes' if p.requested else 'no'}")
    lines.append(f"Active       : {'yes' if p.active else 'no'}")
    lines.append(f"Partition    : {p.partition_path or 'n/a'}" + (f" (label={p.label})" if p.label else ""))
    lines.append(f"Encrypted    : {'yes' if p.encrypted else 'no'}" + (" (unlock required)" if p.unlock_required else ""))
    if p.paths:
        lines.append("Preserved paths:")
        lines.extend(f"  - {path}" for path in p.paths)
    if p.message:
        lines.append(f"Note         : {p.message}")
    lines.append(BAR)
    return "\n".join(lines)


def render_device(device: StorageDevice, permissions: HostPermission | None = None) -> str:
    lines = render_header(f"DEVICE {device.path}")
    lines.append(f"Role      : {KIND_LABELS.get(device.kind, device.kind.value)}")
    lines.append(f"Size      : {format_bytes(device.size_bytes)}   Free: {format_bytes(device.free_bytes)}")
    lines.append(f"Model     : {device.model or 'n/a'}   Serial: {device.serial or 'n/a'}")
    lines.append(f"Transport : {device.transport or 'n/a'}   Removable: {'yes' if device.removable else 'no'}   Read-only: {'yes' if device.readonly else 'no'}")
    if permissions is not None:
        lines.append(
            f"Host perm : {HOST_MODE_LABELS.get(permissions.mode, permissions.mode.value)}"
            + (" (this device approved)" if permissions.allows(device.path) else "")
        )
    if device.warnings:
        for warning in device.warnings:
            lines.append(f"Warning   : {warning}")
    lines.append("")
    lines.append("PARTITIONS")
    if not device.partitions:
        lines.append("  (no partitions)")
    for part in device.partitions:
        lines.append(
            f"  {part.path}  fs={part.fstype or 'raw'}  size={format_bytes(part.size_bytes)}  "
            f"mount={part.mountpoint or '-'} [{part.mount_state}]"
        )
        if part.label or part.partlabel or part.uuid:
            lines.append(f"    label={part.label or '-'} partlabel={part.partlabel or '-'} uuid={part.uuid or '-'}")
        flags = []
        if part.is_running_medium:
            flags.append("running live medium (protected)")
        if part.is_persistence:
            flags.append("live persistence")
        if part.encrypted:
            flags.append("encrypted")
        if part.contains_os:
            flags.append("existing OS evidence: " + ("; ".join(part.os_evidence) or "detected"))
        if part.is_host_storage:
            flags.append("host/internal storage")
        if flags:
            lines.append("    flags: " + ", ".join(flags))
    lines.append(BAR)
    return "\n".join(lines)


def render_permissions(permission: HostPermission) -> str:
    lines = render_header("HOST STORAGE PERMISSION")
    lines.append(f"Policy : {HOST_MODE_LABELS.get(permission.mode, permission.mode.value)}")
    lines.append(f"Devices: {', '.join(permission.device_paths) if permission.device_paths else 'none'}")
    lines.append(f"Granted: {permission.approved_at or 'never'}")
    if permission.note:
        lines.append(f"Note   : {permission.note}")
    lines.append("")
    lines.append("Rules:")
    lines.append("  - Host/internal partitions are read-only by default.")
    lines.append("  - Safe Host Access requires explicit permission for a listed device.")
    lines.append("  - KACS Workspace requires mode=workspace + the confirmation phrase.")
    lines.append("  - Directories are created only inside <mount>/KACS/ after a separate confirmation.")
    lines.append(BAR)
    return "\n".join(lines)


def render_targets(targets: list[InstallTarget], summary: dict) -> str:
    lines = render_header("INSTALLER READINESS (STEP 04 PREVIEW)")
    lines.append(f"Eligible targets    : {', '.join(summary.get('eligible', [])) or 'none'}")
    lines.append(f"Protected live media: {', '.join(summary.get('protected_live_media', [])) or 'none'}")
    lines.append(f"Existing OS disks   : {', '.join(summary.get('existing_os_disks', [])) or 'none'}")
    lines.append("")
    for target in targets:
        status = "ELIGIBLE" if target.eligible_for_installer else "BLOCKED"
        lines.append(
            f"{target.disk_path}  {format_bytes(target.size_bytes)}  {target.transport or '-'}  "
            f"{target.model or '-'}  [{status}]"
        )
        lines.append(f"  bootloader mode     : {target.bootloader_mode}")
        lines.append(f"  existing OS detected: {'yes' if target.existing_os_detected else 'no'}")
        for ev in target.existing_os_evidence:
            lines.append(f"    - {ev}")
        if target.requires_reformat:
            lines.append("  requires_reformat   : yes (STEP 04 must show explicit preview/confirmation)")
        if target.requires_existing_os_confirmation:
            lines.append("  existing OS confirmation required: yes")
        for reason in target.block_reasons:
            lines.append(f"  blocked: {reason}")
    lines.append("")
    lines.append("Read-only discovery only. STEP 03 performs no partitioning, formatting, resizing or bootloader changes.")
    lines.append(BAR)
    return "\n".join(lines)


def render_health(health: StorageHealth) -> str:
    lines = render_header(f"STORAGE HEALTH {health.device}")
    lines.append(f"Status  : {health.status}")
    lines.append(f"Summary : {health.summary}")
    for key, value in health.details.items():
        lines.append(f"{key:<16}: {value}")
    lines.append(BAR)
    return "\n".join(lines)


def render_layout(validation: LayoutValidation) -> str:
    lines = render_header("PERSISTENCE LAYOUT VALIDATION")
    lines.append(f"Total capacity : {format_bytes(validation.total_bytes)}")
    lines.append(f"OS allocation  : {format_bytes(validation.os_bytes)}")
    lines.append(f"Persistence    : {format_bytes(validation.persistence_bytes)}")
    lines.append(f"Reserve+overhead: {format_bytes(validation.reserve_bytes)}")
    lines.append(f"Required total : {format_bytes(validation.required_bytes)}")
    lines.append(f"Result         : {'VALID' if validation.valid else 'REJECTED'}")
    for reason in validation.reasons:
        lines.append(f"  - {reason}")
    lines.append("Note: 20 GB OS + 8 GB persistence is configurable; actual capacity must pass validation.")
    lines.append(BAR)
    return "\n".join(lines)


def render_mount_plan(plan: dict) -> str:
    decision = plan["decision"]
    part = plan["partition"]
    safety = plan["filesystem_safety"]
    lines = render_header("MOUNT PLAN")
    lines.append(f"Partition      : {part['path']}  fs={part['fstype'] or 'unknown'}  label={part['label'] or '-'}")
    lines.append(f"Running medium : {'YES - protected' if part['is_running_medium'] else 'no'}")
    lines.append(f"Filesystem chk : {safety['state']} (writable safe: {'yes' if safety['safe_for_write'] else 'no'})")
    for issue in safety.get("issues", []):
        lines.append(f"  - {issue}")
    lines.append(f"Allowed        : {'yes' if decision['allowed'] else 'no'}")
    if decision["allowed"]:
        lines.append(f"Mount mode     : {decision['mode']}  options={','.join(decision['options'])}")
    lines.append(f"Reason         : {decision['reason']}")
    if decision["allowed"]:
        lines.append("")
        lines.append("Mounting requires explicit confirmation (--confirm).")
    lines.append(BAR)
    return "\n".join(lines)


def render_mount_result(result: dict) -> str:
    lines = render_header("MOUNT COMPLETE")
    lines.append(f"{result['partition']} -> {result['mountpoint']} ({result['mode']})")
    lines.append(f"Options: {','.join(result['options'])}")
    lines.append(f"Policy : {result['reason']}")
    lines.append(BAR)
    return "\n".join(lines)


def render_workspace(result: dict) -> str:
    lines = render_header("KACS WORKSPACE")
    lines.append(f"Root path : {result['root']}")
    for path in result.get("created", []):
        lines.append(f"  created: {path}")
    for path in result.get("existed", []):
        lines.append(f"  existed: {path}")
    lines.append(BAR)
    return "\n".join(lines)


def render_removal(result: dict) -> str:
    lines = render_header("SAFE REMOVAL")
    lines.append(f"Device : {result['device_path']}")
    lines.append(f"Result : {'safe to detach' if result['success'] else 'NOT safe to detach'}")
    for mp in result.get("unmounted", []):
        lines.append(f"  unmounted: {mp}")
    lines.append(f"  sync: {'ok' if result.get('synced') else 'not completed'}")
    for message in result.get("messages", []):
        lines.append(f"  {message}")
    lines.append(BAR)
    return "\n".join(lines)
