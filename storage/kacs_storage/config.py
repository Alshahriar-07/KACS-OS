"""Storage configuration, capacity validation and persistence layout defaults.

The 20 GB OS + 8 GB persistence allocation is configurable. It is NOT approved
for a nominal 32 GB USB device (ADR-018); actual capacity, overhead and free
space headroom are validated before any allocation plan is accepted.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

from .models import LayoutValidation

GB = 1_000_000_000


@dataclass
class PersistenceLayoutConfig:
    main_os_gb: float = 20.0
    persistence_gb: float = 8.0
    reserve_gb: float = 10.0
    reserve_percent: float = 0.05
    min_overhead_gb: float = 1.0

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> "PersistenceLayoutConfig":
        source = os.environ if env is None else env
        def _num(name: str, default: float) -> float:
            raw = source.get(name)
            if raw is None or raw == "":
                return default
            try:
                value = float(raw)
            except ValueError as exc:
                raise ValueError(f"Invalid numeric value for {name}: {raw!r}") from exc
            if value < 0:
                raise ValueError(f"{name} must not be negative")
            return value
        return cls(
            main_os_gb=_num("KACS_OS_ALLOCATION_GB", 20.0),
            persistence_gb=_num("KACS_PERSISTENCE_ALLOCATION_GB", 8.0),
            reserve_gb=_num("KACS_STORAGE_RESERVE_GB", 10.0),
            reserve_percent=_num("KACS_STORAGE_RESERVE_PERCENT", 0.05),
            min_overhead_gb=_num("KACS_STORAGE_OVERHEAD_GB", 1.0),
        )

    def validate_capacity(self, total_bytes: int) -> LayoutValidation:
        if total_bytes <= 0:
            return LayoutValidation(False, max(total_bytes, 0), 0, 0, 0, 0, ["Device capacity is unknown or zero."])
        os_bytes = int(self.main_os_gb * GB)
        persistence_bytes = int(self.persistence_gb * GB)
        reserve_bytes = int(self.reserve_gb * GB)
        overhead_bytes = max(int(self.min_overhead_gb * GB), int(total_bytes * self.reserve_percent))
        required = os_bytes + persistence_bytes + reserve_bytes + overhead_bytes
        reasons: list[str] = []
        if self.main_os_gb <= 0:
            reasons.append("Main OS allocation must be greater than zero.")
        if self.persistence_gb <= 0:
            reasons.append("Persistence allocation must be greater than zero.")
        if required > total_bytes:
            reasons.append(
                f"Requested {self.main_os_gb:g} GB OS + {self.persistence_gb:g} GB persistence + "
                f"{self.reserve_gb:g} GB reserve + {overhead_bytes / GB:.2f} GB overhead requires "
                f"{required / GB:.2f} GB, but device capacity is only {total_bytes / GB:.2f} GB."
            )
        if total_bytes < 64 * GB and required > total_bytes:
            reasons.append("ADR-018: the 20 GB OS + 8 GB persistence layout is not approved on a nominal 32 GB USB.")
        return LayoutValidation(
            valid=not reasons,
            total_bytes=total_bytes,
            required_bytes=required,
            os_bytes=os_bytes,
            persistence_bytes=persistence_bytes,
            reserve_bytes=reserve_bytes + overhead_bytes,
            reasons=reasons,
        )


def parse_capacity_text(text: str) -> int:
    """Parse capacities such as '64G', '32GB', '500M', or raw bytes."""
    value = text.strip().upper().replace("IB", "B").replace(" ", "")
    if not value:
        raise ValueError("empty capacity")
    multipliers = {"B": 1, "K": 1_000, "M": 1_000_000, "G": 1_000_000_000, "T": 1_000_000_000_000}
    if value.endswith("B") and len(value) > 1 and value[-2] in multipliers:
        number = value[:-2]
        unit = value[-2]
    elif value[-1] in multipliers:
        number = value[:-1]
        unit = value[-1]
    else:
        number = value
        unit = "B"
    try:
        amount = float(number)
    except ValueError as exc:
        raise ValueError(f"invalid capacity: {text!r}") from exc
    if amount < 0:
        raise ValueError("capacity must not be negative")
    return int(amount * multipliers[unit])
