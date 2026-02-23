"""Auto-assign vans to IN drivers for a given date.

Replicates the manual multi-step process:
1. Read all 3 sources
2. Build available-van list (active, not VOR, not GROUNDED)
3. Get IN drivers from Daily Scale snapshot
4. Fuzzy-match each IN driver to Van List driver records
5. Auto-register unmatched IN drivers in Van List DB
6. Delete existing daily_assignments for the target date
7. Insert new daily_assignments pairing each driver with the next available van
8. Return result summary
"""

from __future__ import annotations

import logging
import sqlite3
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from agente.config import VANLIST_DB, DAILYSCALE_DB, FLEETCONTROL_JSON, DEFAULT_VOR_DAYS
from agente.readers.vanlist_reader import read_vanlist, VanRow
from agente.readers.dailyscale_reader import read_dailyscale
from agente.readers.fleetcontrol_reader import read_fleetcontrol
from agente.utils.name_matcher import fuzzy_match_name, normalize_registration

log = logging.getLogger(__name__)


@dataclass
class AssignedPair:
    van_code: str
    driver_name: str
    driver_employee_id: str
    auto_registered: bool = False


@dataclass
class AutoAssignResult:
    date: str
    assigned: list[AssignedPair] = field(default_factory=list)
    unmatched_drivers: list[str] = field(default_factory=list)
    total_in_drivers: int = 0
    total_available_vans: int = 0
    total_assigned: int = 0
    auto_registered_count: int = 0


def build_available_vans(
    vanlist_vans: list[VanRow],
    vor_regs: set[str],
    fleet_regs: set[str],
) -> list[VanRow]:
    """Return active, non-VOR, non-GROUNDED vans sorted: fleet vans first, then vanlist-only."""
    available: list[VanRow] = []
    for v in vanlist_vans:
        if not v.active:
            continue
        reg = normalize_registration(v.code)
        if reg in vor_regs:
            continue
        if v.operational_status and v.operational_status.upper() == "GROUNDED":
            continue
        available.append(v)

    # Partition: fleet-confirmed vans first, then vanlist-only
    in_fleet = [v for v in available if normalize_registration(v.code) in fleet_regs]
    vanlist_only = [v for v in available if normalize_registration(v.code) not in fleet_regs]

    return in_fleet + vanlist_only


def auto_assign(
    target_date: date,
    vor_days: int = DEFAULT_VOR_DAYS,
    vanlist_db: Path = VANLIST_DB,
    dailyscale_db: Path = DAILYSCALE_DB,
    fleetcontrol_json: Path = FLEETCONTROL_JSON,
) -> AutoAssignResult:
    """Auto-assign vans to all IN drivers for the target date.

    Opens Van List DB in read-write mode to insert assignments.
    """
    date_str = target_date.isoformat()
    log.info("Auto-assign starting for %s", date_str)

    # ── Step 1: Read all 3 sources ──
    vanlist_data = read_vanlist(vanlist_db, date_str)
    scale_data = read_dailyscale(dailyscale_db, date_str)
    fleet_data = read_fleetcontrol(fleetcontrol_json, target_date, vor_days)

    if not scale_data.has_snapshot:
        raise ValueError(f"No Daily Scale snapshot for {date_str} – cannot auto-assign")

    # ── Step 2: Build available-van list ──
    vor_regs = {normalize_registration(fv.reg) for fv in fleet_data.vor_vehicles}
    fleet_regs = {normalize_registration(fv.reg) for fv in fleet_data.vehicles}

    available_vans = build_available_vans(vanlist_data.vans, vor_regs, fleet_regs)
    log.info("Available vans: %d", len(available_vans))

    # ── Step 3: Get IN drivers from Daily Scale ──
    in_drivers = [
        entry for entry in scale_data.driver_entries
        if entry.status_raw.strip().lower() == "in"
    ]
    log.info("IN drivers from Daily Scale: %d", len(in_drivers))

    # ── Step 4: Fuzzy-match IN drivers to Van List driver records ──
    vanlist_names = [d.name.strip() for d in vanlist_data.drivers if d.name.strip()]
    vanlist_driver_map = {
        d.name.strip().lower(): d for d in vanlist_data.drivers if d.name.strip()
    }

    matched_drivers: list[tuple[str, int, str, bool]] = []  # (name, driver_id, employee_id, auto_reg)
    unmatched: list[str] = []

    for entry in in_drivers:
        scale_name = entry.name.strip()
        if not scale_name:
            continue

        matched_name = fuzzy_match_name(scale_name, vanlist_names)
        if matched_name:
            driver_row = vanlist_driver_map[matched_name.strip().lower()]
            matched_drivers.append((matched_name, driver_row.id, driver_row.employee_id, False))
            log.debug("Matched: %s -> %s (id=%d)", scale_name, matched_name, driver_row.id)
        else:
            unmatched.append(scale_name)
            log.debug("No match for: %s", scale_name)

    # ── Step 5 & 6 & 7: Write to Van List DB (read-write) ──
    conn = sqlite3.connect(str(vanlist_db))
    conn.row_factory = sqlite3.Row
    try:
        # Step 5: Auto-register unmatched drivers
        auto_reg_count = 0
        for name in unmatched:
            auto_reg_count += 1
            employee_id = f"AUTO_{auto_reg_count:03d}"
            cursor = conn.execute(
                "INSERT INTO drivers (employee_id, name, active) VALUES (?, ?, 1)",
                (employee_id, name),
            )
            new_id = cursor.lastrowid
            matched_drivers.append((name, new_id, employee_id, True))
            log.info("Auto-registered driver: %s (id=%d, emp=%s)", name, new_id, employee_id)

        # Step 6: Delete existing assignments for this date
        deleted = conn.execute(
            "DELETE FROM daily_assignments WHERE assignment_date = ?",
            (date_str,),
        ).rowcount
        log.info("Deleted %d existing assignments for %s", deleted, date_str)

        # Step 7: Insert new assignments
        assigned: list[AssignedPair] = []
        van_iter = iter(available_vans)

        for driver_name, driver_id, employee_id, auto_reg in matched_drivers:
            van = next(van_iter, None)
            if van is None:
                log.warning("Ran out of available vans – %d drivers left unassigned", 1)
                break

            conn.execute(
                "INSERT INTO daily_assignments (assignment_date, van_id, driver_id, notes, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, datetime('now'), datetime('now'))",
                (date_str, van.id, driver_id, "auto-assign"),
            )
            assigned.append(AssignedPair(
                van_code=van.code,
                driver_name=driver_name,
                driver_employee_id=employee_id,
                auto_registered=auto_reg,
            ))
            log.debug("Assigned: %s -> %s", driver_name, van.code)

        conn.commit()
        log.info("Committed %d assignments", len(assigned))

    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    return AutoAssignResult(
        date=date_str,
        assigned=assigned,
        unmatched_drivers=[],  # all unmatched were auto-registered
        total_in_drivers=len(in_drivers),
        total_available_vans=len(available_vans),
        total_assigned=len(assigned),
        auto_registered_count=auto_reg_count,
    )
