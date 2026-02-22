"""Read Van List 2026 SQLite database (read-only).

Tables used:
  vans          – code (plate), description, operational_status, active
  drivers       – employee_id, name, active
  daily_assignments – assignment_date, van_id, driver_id, notes
  driver_van_preassignments – driver_id, van_id
"""

from __future__ import annotations

import logging
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

log = logging.getLogger(__name__)


@dataclass
class VanRow:
    id: int
    code: str
    description: Optional[str]
    operational_status: Optional[str]
    active: bool


@dataclass
class DriverRow:
    id: int
    employee_id: str
    name: str
    active: bool


@dataclass
class AssignmentRow:
    id: int
    assignment_date: str
    van_id: Optional[int]
    driver_id: Optional[int]
    notes: Optional[str]
    van_code: Optional[str] = None
    driver_name: Optional[str] = None


@dataclass
class PreassignmentRow:
    driver_id: int
    van_id: int
    driver_name: Optional[str] = None
    van_code: Optional[str] = None


@dataclass
class VanListData:
    vans: list[VanRow]
    drivers: list[DriverRow]
    assignments: list[AssignmentRow]
    preassignments: list[PreassignmentRow]


def read_vanlist(db_path: Path, target_date: str) -> VanListData:
    """Read all relevant data from the Van List database for a given date.

    Args:
        db_path: Path to vanlist.db
        target_date: ISO date string (YYYY-MM-DD)
    """
    if not db_path.exists():
        raise FileNotFoundError(f"Van List DB not found: {db_path}")

    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row

    try:
        # Active vans
        vans = [
            VanRow(
                id=r["id"],
                code=r["code"],
                description=r["description"],
                operational_status=r["operational_status"],
                active=bool(r["active"]),
            )
            for r in conn.execute(
                "SELECT id, code, description, operational_status, active FROM vans"
            ).fetchall()
        ]
        log.info("Van List: %d vans loaded (%d active)", len(vans), sum(1 for v in vans if v.active))

        # Active drivers
        drivers = [
            DriverRow(
                id=r["id"],
                employee_id=r["employee_id"],
                name=r["name"],
                active=bool(r["active"]),
            )
            for r in conn.execute(
                "SELECT id, employee_id, name, active FROM drivers"
            ).fetchall()
        ]
        log.info("Van List: %d drivers loaded (%d active)", len(drivers), sum(1 for d in drivers if d.active))

        # Build lookup maps for JOINs
        van_map = {v.id: v.code for v in vans}
        driver_map = {d.id: d.name for d in drivers}

        # Assignments for the target date
        assignments = []
        for r in conn.execute(
            "SELECT id, assignment_date, van_id, driver_id, notes "
            "FROM daily_assignments WHERE assignment_date = ?",
            (target_date,),
        ).fetchall():
            assignments.append(
                AssignmentRow(
                    id=r["id"],
                    assignment_date=r["assignment_date"],
                    van_id=r["van_id"],
                    driver_id=r["driver_id"],
                    notes=r["notes"],
                    van_code=van_map.get(r["van_id"]) if r["van_id"] else None,
                    driver_name=driver_map.get(r["driver_id"]) if r["driver_id"] else None,
                )
            )
        log.info("Van List: %d assignments for %s", len(assignments), target_date)

        # Preassignments
        preassignments = []
        for r in conn.execute(
            "SELECT driver_id, van_id FROM driver_van_preassignments"
        ).fetchall():
            preassignments.append(
                PreassignmentRow(
                    driver_id=r["driver_id"],
                    van_id=r["van_id"],
                    driver_name=driver_map.get(r["driver_id"]),
                    van_code=van_map.get(r["van_id"]),
                )
            )
        log.info("Van List: %d preassignments loaded", len(preassignments))

        return VanListData(
            vans=vans,
            drivers=drivers,
            assignments=assignments,
            preassignments=preassignments,
        )
    finally:
        conn.close()
