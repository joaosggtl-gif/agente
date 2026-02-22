"""Unified van record merging all three sources."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from agente.models.enums import VanStatus


@dataclass
class UnifiedVan:
    registration: str                          # normalised plate (uppercase, stripped)
    status: VanStatus = VanStatus.OPERATIONAL

    # Van List fields
    vanlist_id: Optional[int] = None
    vanlist_code: Optional[str] = None
    vanlist_description: Optional[str] = None
    vanlist_active: bool = True

    # Fleet Control fields
    fleet_id: Optional[str] = None
    fleet_make: Optional[str] = None
    fleet_model: Optional[str] = None
    fleet_year: Optional[str] = None
    fleet_vor: bool = False
    fleet_vor_date: Optional[str] = None       # date of latest VOR service
    fleet_vor_work: Optional[str] = None

    # Daily Scale fields
    scale_van_number: Optional[str] = None
    scale_plate: Optional[str] = None

    # Sources that contributed to this record
    sources: list[str] = field(default_factory=list)

    @property
    def is_available(self) -> bool:
        return self.status == VanStatus.OPERATIONAL
