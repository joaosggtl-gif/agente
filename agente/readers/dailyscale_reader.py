"""Read Daily Scale SQLite database (read-only).

Tables used:
  snapshots – date, full_data (JSON list of {driver, status}), driver_list (JSON)
  drivers   – name, active
  vans      – van_number, plate, active
"""

from __future__ import annotations

import json
import logging
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

log = logging.getLogger(__name__)


@dataclass
class ScaleDriverEntry:
    """A single driver row from a Daily Scale snapshot."""
    name: str
    status_raw: str  # "In", "OFF", "Office", "office", ""


@dataclass
class ScaleVanEntry:
    """A van registered in the Daily Scale system."""
    van_number: str
    plate: Optional[str]
    active: bool


@dataclass
class DailyScaleData:
    snapshot_date: Optional[str]
    driver_entries: list[ScaleDriverEntry]
    driver_list: list[str]          # canonical list of driver names
    vans: list[ScaleVanEntry]
    in_count: Optional[int]
    has_snapshot: bool


def read_dailyscale(db_path: Path, target_date: str) -> DailyScaleData:
    """Read snapshot and reference data from the Daily Scale database.

    Args:
        db_path: Path to drivers.db
        target_date: ISO date string (YYYY-MM-DD)
    """
    if not db_path.exists():
        raise FileNotFoundError(f"Daily Scale DB not found: {db_path}")

    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row

    try:
        # Snapshot for the target date
        row = conn.execute(
            "SELECT date, full_data, driver_list, in_count FROM snapshots WHERE date = ?",
            (target_date,),
        ).fetchone()

        driver_entries: list[ScaleDriverEntry] = []
        driver_list_names: list[str] = []
        in_count: Optional[int] = None
        has_snapshot = False

        if row:
            has_snapshot = True
            in_count = row["in_count"]
            full_data = json.loads(row["full_data"])
            for entry in full_data:
                driver_entries.append(
                    ScaleDriverEntry(
                        name=entry.get("driver", ""),
                        status_raw=entry.get("status", ""),
                    )
                )
            driver_list_names = json.loads(row["driver_list"])
            log.info(
                "Daily Scale: snapshot for %s – %d entries, %s IN",
                target_date,
                len(driver_entries),
                in_count,
            )
        else:
            log.warning("Daily Scale: NO snapshot for %s", target_date)

        # Vans registered in Daily Scale
        vans = [
            ScaleVanEntry(
                van_number=r["van_number"],
                plate=r["plate"],
                active=bool(r["active"]),
            )
            for r in conn.execute(
                "SELECT van_number, plate, active FROM vans"
            ).fetchall()
        ]
        log.info("Daily Scale: %d vans in registry", len(vans))

        return DailyScaleData(
            snapshot_date=target_date if has_snapshot else None,
            driver_entries=driver_entries,
            driver_list=driver_list_names,
            vans=vans,
            in_count=in_count,
            has_snapshot=has_snapshot,
        )
    finally:
        conn.close()
