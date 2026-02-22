"""Unified driver record merging Van List and Daily Scale."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from agente.models.enums import DriverStatus


@dataclass
class UnifiedDriver:
    name: str                                  # canonical name (from Van List if available)
    status: DriverStatus = DriverStatus.UNKNOWN

    # Van List fields
    vanlist_id: Optional[int] = None
    vanlist_employee_id: Optional[str] = None
    vanlist_active: bool = True

    # Daily Scale fields
    scale_name: Optional[str] = None
    scale_status_raw: Optional[str] = None     # raw string from snapshot

    # Sources that contributed to this record
    sources: list[str] = field(default_factory=list)

    @property
    def is_available(self) -> bool:
        return self.status == DriverStatus.AVAILABLE_IN
