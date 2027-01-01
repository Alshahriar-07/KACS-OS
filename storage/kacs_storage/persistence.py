"""Live USB persistence validation and configuration rendering.

STEP 03 implements persistence inspection, configuration validation and boot
status reporting. It does not format partitions, create LUKS containers or
modify a USB device. Booting a rebuilt image with persistence enabled is an
image-level verification task (blocked while ISO builds are disallowed).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable

from .models import Partition, PersistenceInfo, PersistenceStatus

PERSISTENCE_LABEL = "persistence"
LUKS_FSTYPES = {"crypto_LUKS", "crypto_LUKS2"}

# Critical settings kept on persistence; large expandable data belongs on
# installed/internal storage instead.
KACS_PERSISTENT_PATHS: tuple[str, ...] = (
    "/home",
    "/etc/NetworkManager/system-connections",
    "/etc/openvpn",
    "/etc/wireguard",
    "/etc/ssh",
    "/etc/kacs",
)

_OPTION_RE = re.compile(r"^[a-z][a-z0-9_-]*(=[A-Za-z0-9_./:-]+)?$")


@dataclass
class PersistenceConf:
    entries: list[tuple[str, str]] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def valid(self) -> bool:
        return not self.errors

    @property
    def paths(self) -> list[str]:
        return [path for path, _ in self.entries]

    @property
    def full_root_overlay(self) -> bool:
        return any(path == "/" for path in self.paths)


def parse_persistence_conf(text: str) -> PersistenceConf:
    result = PersistenceConf()
    for lineno, raw in enumerate(text.splitlines(), start=1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) < 2:
            result.errors.append(f"line {lineno}: expected '<path> <options>'")
            continue
        path = parts[0]
        if "\x00" in path or not path.startswith("/"):
            result.errors.append(f"line {lineno}: path must be absolute: {path!r}")
            continue
        if any(segment == ".." for segment in path.split("/")):
            result.errors.append(f"line {lineno}: path traversal is not allowed: {path}")
            continue
        options = " ".join(parts[1:])
        tokens = options.split()
        if not tokens or any(not _OPTION_RE.match(token) for token in tokens):
            result.errors.append(f"line {lineno}: invalid persistence options: {options!r}")
            continue
        result.entries.append((path, options))
    if not result.entries and not result.errors:
        result.errors.append("persistence.conf has no entries")
    if result.full_root_overlay:
        result.warnings.append(
            "Persistence entry '/ union' overlays the whole root filesystem; "
            "KACS prefers selective critical paths."
        )
    return result


def render_persistence_conf(paths: tuple[str, ...] | list[str] | None = None) -> str:
    selected = list(paths) if paths is not None else list(KACS_PERSISTENT_PATHS)
    lines = [
        "# KACS OS selective live persistence configuration",
        "# Install on the 'persistence' partition as /persistence.conf (ext4).",
        "# Large data such as models, caches and projects belongs on internal storage.",
    ]
    for path in selected:
        lines.append(f"{path} union")
    return "\n".join(lines) + "\n"


def validate_persistence_partition(
    partition: Partition,
    *,
    conf_text: str | None = None,
    label: str = PERSISTENCE_LABEL,
) -> PersistenceInfo:
    info = PersistenceInfo(partition_path=partition.path, label=partition.label)
    fstype = (partition.fstype or "").strip()
    fstype_l = fstype.lower()
    encrypted = bool(partition.encrypted) or fstype in LUKS_FSTYPES or fstype_l.startswith("crypto_luks")
    info.encrypted = encrypted

    if (partition.label or "").strip().lower() != label.lower():
        info.status = PersistenceStatus.NOT_CONFIGURED
        info.message = f"Partition label is not '{label}'."
        return info

    if encrypted:
        info.status = PersistenceStatus.ENCRYPTED_LOCKED
        info.unlock_required = True
        info.message = (
            "Encrypted persistence container detected (LUKS). "
            "It must be unlocked by the live-boot stack before persistence.conf can be validated."
        )
        return info

    if fstype_l != "ext4":
        info.status = PersistenceStatus.INVALID
        info.message = f"Persistence partition filesystem must be ext4; found {fstype or 'unknown'}."
        return info

    if conf_text is None:
        info.status = PersistenceStatus.AVAILABLE
        info.message = "Persistence partition detected; persistence.conf was not inspected (partition not mounted)."
        return info

    parsed = parse_persistence_conf(conf_text)
    if not parsed.valid:
        info.status = PersistenceStatus.INVALID
        info.message = "; ".join(parsed.errors)
        return info
    info.status = PersistenceStatus.AVAILABLE
    info.paths = parsed.paths
    message = f"Persistence is available with {len(parsed.paths)} configured path(s)."
    if parsed.warnings:
        message += " " + " ".join(parsed.warnings)
    info.message = message
    return info


def detect_persistence(
    partitions: list[Partition],
    *,
    requested: bool = False,
    conf_reader: Callable[[str], str | None] | None = None,
    label: str = PERSISTENCE_LABEL,
) -> PersistenceInfo:
    """Inspect attached partitions and report persistence availability.

    If persistence is requested by the boot command line but unavailable,
    callers must continue in temporary live mode (safe fallback) with a clear warning.
    """
    candidates = [p for p in partitions if (p.label or "").strip().lower() == label.lower()]
    if not candidates:
        info = PersistenceInfo(
            status=PersistenceStatus.NOT_CONFIGURED,
            requested=requested,
            message="No partition labelled 'persistence' was detected.",
        )
        if requested:
            info.message += " Boot continues in temporary live mode."
        return info

    # Prefer an already-mounted clean ext4 persistence partition over locked LUKS.
    def sort_key(p: Partition) -> tuple[int, int]:
        encrypted = p.encrypted or (p.fstype or "").lower() in LUKS_FSTYPES
        return (1 if encrypted else 0, 0 if p.mounted else 1)
    candidate = sorted(candidates, key=sort_key)[0]
    conf_text: str | None = None
    if candidate.mounted and conf_reader is not None:
        try:
            conf_text = conf_reader(candidate.mountpoint.rstrip("/") + "/persistence.conf")
        except Exception:
            conf_text = None
    info = validate_persistence_partition(candidate, conf_text=conf_text, label=label)
    info.requested = requested
    if requested:
        if info.status == PersistenceStatus.AVAILABLE:
            info.active = True
            info.message = "Persistence requested and available. " + info.message
        else:
            info.active = False
            info.message = (
                "Persistence was requested but is unavailable; continuing in temporary live mode. " + info.message
            )
    else:
        info.message = "Persistence partition detected but not enabled for this boot. " + info.message
    return info
