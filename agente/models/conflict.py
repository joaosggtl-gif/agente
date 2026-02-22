"""Conflict and consolidation result models."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from agente.models.enums import ConflictCategory, ConflictSeverity
from agente.models.assignment import ValidatedAssignment, UnassignedVan, UnassignedDriver


@dataclass
class Conflict:
    category: ConflictCategory
    severity: ConflictSeverity
    entity: str                          # e.g. van reg or driver name
    message: str
    source: str                          # which system triggered it
    resolution: str                      # what action was taken

    def to_dict(self) -> dict:
        return {
            "category": self.category.value,
            "severity": self.severity.value,
            "entity": self.entity,
            "message": self.message,
            "source": self.source,
            "resolution": self.resolution,
        }


@dataclass
class ConsolidationStats:
    total_vans: int = 0
    total_drivers: int = 0
    vans_operational: int = 0
    vans_vor: int = 0
    vans_grounded: int = 0
    vans_inactive: int = 0
    drivers_in: int = 0
    drivers_off: int = 0
    assignments_accepted: int = 0
    assignments_rejected: int = 0
    assignments_from_preassign: int = 0
    unassigned_vans: int = 0
    unassigned_drivers: int = 0
    conflicts_critical: int = 0
    conflicts_warning: int = 0
    conflicts_info: int = 0


@dataclass
class ConsolidationResult:
    date: str
    assignments: list[ValidatedAssignment] = field(default_factory=list)
    rejected_assignments: list[dict] = field(default_factory=list)
    unassigned_vans: list[UnassignedVan] = field(default_factory=list)
    unassigned_drivers: list[UnassignedDriver] = field(default_factory=list)
    conflicts: list[Conflict] = field(default_factory=list)
    stats: ConsolidationStats = field(default_factory=ConsolidationStats)
    justifications: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "date": self.date,
            "assignments": [
                {
                    "van": a.van_registration,
                    "driver": a.driver_name,
                    "source": a.source,
                    "van_status": a.van_status,
                    "driver_status": a.driver_status,
                    "warnings": a.warnings,
                    "notes": a.notes,
                }
                for a in self.assignments
            ],
            "rejected_assignments": self.rejected_assignments,
            "unassigned_vans": [
                {"registration": v.registration, "status": v.status, "reason": v.reason}
                for v in self.unassigned_vans
            ],
            "unassigned_drivers": [
                {"name": d.name, "status": d.status, "reason": d.reason}
                for d in self.unassigned_drivers
            ],
            "conflicts": [c.to_dict() for c in self.conflicts],
            "stats": {
                "total_vans": self.stats.total_vans,
                "total_drivers": self.stats.total_drivers,
                "vans_operational": self.stats.vans_operational,
                "vans_vor": self.stats.vans_vor,
                "vans_grounded": self.stats.vans_grounded,
                "vans_inactive": self.stats.vans_inactive,
                "drivers_in": self.stats.drivers_in,
                "drivers_off": self.stats.drivers_off,
                "assignments_accepted": self.stats.assignments_accepted,
                "assignments_rejected": self.stats.assignments_rejected,
                "assignments_from_preassign": self.stats.assignments_from_preassign,
                "unassigned_vans": self.stats.unassigned_vans,
                "unassigned_drivers": self.stats.unassigned_drivers,
                "conflicts_critical": self.stats.conflicts_critical,
                "conflicts_warning": self.stats.conflicts_warning,
                "conflicts_info": self.stats.conflicts_info,
            },
        }
