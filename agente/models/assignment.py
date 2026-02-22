"""Assignment-related models."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class ValidatedAssignment:
    van_registration: str
    driver_name: str
    source: str                          # "vanlist", "preassignment", "manual"
    warnings: list[str] = field(default_factory=list)
    van_status: Optional[str] = None
    driver_status: Optional[str] = None
    notes: Optional[str] = None

    @property
    def has_warnings(self) -> bool:
        return len(self.warnings) > 0


@dataclass
class UnassignedVan:
    registration: str
    status: str
    reason: str


@dataclass
class UnassignedDriver:
    name: str
    status: str
    reason: str
