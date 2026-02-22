"""Main consolidation pipeline (10 steps)."""

from __future__ import annotations

import logging
from datetime import date
from pathlib import Path

from agente.config import VANLIST_DB, DAILYSCALE_DB, FLEETCONTROL_JSON, DEFAULT_VOR_DAYS
from agente.models.enums import (
    VanStatus, DriverStatus, ConflictCategory, ConflictSeverity,
)
from agente.models.van import UnifiedVan
from agente.models.driver import UnifiedDriver
from agente.models.assignment import ValidatedAssignment, UnassignedVan, UnassignedDriver
from agente.models.conflict import Conflict, ConsolidationResult, ConsolidationStats
from agente.readers.vanlist_reader import read_vanlist
from agente.readers.dailyscale_reader import read_dailyscale
from agente.readers.fleetcontrol_reader import read_fleetcontrol
from agente.engine.matcher import build_van_registry, build_driver_registry
from agente.engine.blocker import (
    evaluate_van_blocks,
    apply_vanlist_operational_status,
    evaluate_driver_availability,
)
from agente.engine.validator import validate_assignments
from agente.utils.name_matcher import normalize_registration, fuzzy_match_name

log = logging.getLogger(__name__)


def consolidate(target_date: date, vor_days: int = DEFAULT_VOR_DAYS) -> ConsolidationResult:
    """Run the full 10-step consolidation pipeline."""
    date_str = target_date.isoformat()
    justifications: list[str] = []

    def justify(msg: str) -> None:
        justifications.append(msg)
        log.info(msg)

    justify(f"=== Consolidation for {date_str} ===")

    # ── Step 1: Read the 3 sources ──
    justify("Step 1: Reading sources")
    vanlist_data = read_vanlist(VANLIST_DB, date_str)
    scale_data = read_dailyscale(DAILYSCALE_DB, date_str)
    fleet_data = read_fleetcontrol(FLEETCONTROL_JSON, target_date, vor_days)
    justify(
        f"  Van List: {len(vanlist_data.vans)} vans, {len(vanlist_data.drivers)} drivers, "
        f"{len(vanlist_data.assignments)} assignments, {len(vanlist_data.preassignments)} preassignments"
    )
    justify(
        f"  Daily Scale: {'snapshot found' if scale_data.has_snapshot else 'NO SNAPSHOT'}, "
        f"{len(scale_data.driver_entries)} driver entries"
    )
    justify(
        f"  Fleet Control: {len(fleet_data.vehicles)} vehicles, "
        f"{len(fleet_data.vor_vehicles)} VOR"
    )

    all_conflicts: list[Conflict] = []

    # ── Step 2: Build unified van registry ──
    justify("Step 2: Building unified van registry")
    van_registry = build_van_registry(vanlist_data, fleet_data, scale_data)
    justify(f"  {len(van_registry)} unified vans")

    # ── Step 3: Build unified driver registry ──
    justify("Step 3: Building unified driver registry")
    driver_registry = build_driver_registry(vanlist_data, scale_data)
    justify(f"  {len(driver_registry)} unified drivers")

    # ── Step 4: Evaluate van blocks ──
    justify("Step 4: Evaluating van blocks")
    conflicts_step4 = evaluate_van_blocks(van_registry)
    apply_vanlist_operational_status(van_registry, vanlist_data.vans)
    all_conflicts.extend(conflicts_step4)

    vor_count = sum(1 for v in van_registry.values() if v.status == VanStatus.VOR_BLOCKED)
    grounded_count = sum(1 for v in van_registry.values() if v.status == VanStatus.GROUNDED)
    inactive_count = sum(1 for v in van_registry.values() if v.status == VanStatus.INACTIVE)
    justify(f"  VOR: {vor_count}, GROUNDED: {grounded_count}, INACTIVE: {inactive_count}")

    # ── Step 5: Evaluate driver availability ──
    justify("Step 5: Evaluating driver availability")
    conflicts_step5 = evaluate_driver_availability(driver_registry, scale_data.has_snapshot)
    all_conflicts.extend(conflicts_step5)

    in_count = sum(1 for d in driver_registry.values() if d.status == DriverStatus.AVAILABLE_IN)
    justify(f"  Drivers IN: {in_count}")

    # ── Step 6: Validate existing Van List assignments ──
    justify("Step 6: Validating Van List assignments")
    assignments: list[ValidatedAssignment] = []
    rejected: list[dict] = []
    assigned_van_regs: set[str] = set()
    assigned_driver_keys: set[str] = set()

    for a in vanlist_data.assignments:
        van_reg = normalize_registration(a.van_code) if a.van_code else None
        driver_name = a.driver_name

        if not van_reg or not driver_name:
            justify(f"  SKIP assignment #{a.id}: missing van or driver")
            continue

        van = van_registry.get(van_reg)
        driver_key = driver_name.strip().lower()
        driver = driver_registry.get(driver_key)

        warnings: list[str] = []

        # VOR? → REJECT (CRITICAL)
        if van and van.status == VanStatus.VOR_BLOCKED:
            conflict = Conflict(
                category=ConflictCategory.SECURITY_BLOCK,
                severity=ConflictSeverity.CRITICAL,
                entity=van_reg,
                message=f"Assignment REJECTED: van {van_reg} is VOR (since {van.fleet_vor_date})",
                source="fleet",
                resolution=f"Assignment of {driver_name} to {van_reg} REJECTED – VOR block",
            )
            all_conflicts.append(conflict)
            rejected.append({
                "van": van_reg,
                "driver": driver_name,
                "reason": "VOR_BLOCKED",
                "vor_date": van.fleet_vor_date,
            })
            justify(f"  REJECT: {driver_name} -> {van_reg} (VOR since {van.fleet_vor_date})")
            continue

        # GROUNDED? → accept with warning
        if van and van.status == VanStatus.GROUNDED:
            warnings.append(f"Van {van_reg} is GROUNDED")
            justify(f"  WARNING: {van_reg} is GROUNDED, accepting assignment")

        # Driver not IN? → accept with warning
        if driver and not driver.is_available:
            warnings.append(f"Driver {driver_name} status: {driver.status.value}")
            if driver.status != DriverStatus.NO_SCALE_DATA:
                all_conflicts.append(Conflict(
                    category=ConflictCategory.SCHEDULE_CONFLICT,
                    severity=ConflictSeverity.WARNING,
                    entity=driver_name,
                    message=f"Driver {driver_name} is {driver.status.value} but has assignment",
                    source="scale",
                    resolution="Assignment accepted with warning",
                ))
            justify(f"  WARNING: {driver_name} is {driver.status.value}, accepting assignment")

        va = ValidatedAssignment(
            van_registration=van_reg,
            driver_name=driver_name,
            source="vanlist",
            warnings=warnings,
            van_status=van.status.value if van else "UNKNOWN",
            driver_status=driver.status.value if driver else "UNKNOWN",
            notes=a.notes,
        )
        assignments.append(va)
        assigned_van_regs.add(van_reg)
        assigned_driver_keys.add(driver_key)
        justify(f"  ACCEPT: {driver_name} -> {van_reg}" + (f" [{', '.join(warnings)}]" if warnings else ""))

    justify(f"  {len(assignments)} accepted, {len(rejected)} rejected")

    # ── Step 7: Apply preassignments for unassigned IN drivers ──
    justify("Step 7: Applying preassignments")
    preassign_count = 0

    # Build lookup: vanlist driver_id -> driver key
    driver_id_to_key = {}
    for key, d in driver_registry.items():
        if d.vanlist_id is not None:
            driver_id_to_key[d.vanlist_id] = key

    # Build lookup: vanlist van_id -> van reg
    van_id_to_reg = {}
    for v in vanlist_data.vans:
        reg = normalize_registration(v.code)
        van_id_to_reg[v.id] = reg

    for pa in vanlist_data.preassignments:
        driver_key = driver_id_to_key.get(pa.driver_id)
        van_reg = van_id_to_reg.get(pa.van_id)

        if not driver_key or not van_reg:
            continue

        driver = driver_registry.get(driver_key)
        van = van_registry.get(van_reg)

        if not driver or not van:
            continue

        # Only apply if driver is IN and not already assigned
        if driver_key in assigned_driver_keys:
            continue
        if van_reg in assigned_van_regs:
            continue
        if not driver.is_available:
            continue

        warnings: list[str] = []

        # VOR? → SKIP
        if van.status == VanStatus.VOR_BLOCKED:
            all_conflicts.append(Conflict(
                category=ConflictCategory.PREASSIGN_BLOCKED,
                severity=ConflictSeverity.CRITICAL,
                entity=van_reg,
                message=f"Preassignment of {driver.name} to {van_reg} blocked – VOR",
                source="fleet",
                resolution="Preassignment SKIPPED – VOR block",
            ))
            justify(f"  SKIP preassign: {driver.name} -> {van_reg} (VOR)")
            continue

        # GROUNDED? → assign with warning
        if van.status == VanStatus.GROUNDED:
            warnings.append(f"Van {van_reg} is GROUNDED")
            justify(f"  WARNING: preassign {driver.name} -> {van_reg} (GROUNDED)")

        va = ValidatedAssignment(
            van_registration=van_reg,
            driver_name=driver.name,
            source="preassignment",
            warnings=warnings,
            van_status=van.status.value,
            driver_status=driver.status.value,
        )
        assignments.append(va)
        assigned_van_regs.add(van_reg)
        assigned_driver_keys.add(driver_key)
        preassign_count += 1
        justify(f"  PREASSIGN: {driver.name} -> {van_reg}" + (f" [{', '.join(warnings)}]" if warnings else ""))

    justify(f"  {preassign_count} preassignments applied")

    # ── Step 8: Collect unassigned entities ──
    justify("Step 8: Collecting unassigned entities")
    unassigned_vans: list[UnassignedVan] = []
    for reg, van in van_registry.items():
        if reg in assigned_van_regs:
            continue
        if van.status in (VanStatus.OPERATIONAL, VanStatus.VANLIST_ONLY):
            unassigned_vans.append(UnassignedVan(
                registration=reg,
                status=van.status.value,
                reason="No driver assigned",
            ))
        elif van.status == VanStatus.VOR_BLOCKED:
            unassigned_vans.append(UnassignedVan(
                registration=reg,
                status=van.status.value,
                reason=f"VOR since {van.fleet_vor_date}",
            ))
        elif van.status == VanStatus.GROUNDED:
            unassigned_vans.append(UnassignedVan(
                registration=reg,
                status=van.status.value,
                reason="GROUNDED",
            ))

    unassigned_drivers: list[UnassignedDriver] = []
    for key, driver in driver_registry.items():
        if key in assigned_driver_keys:
            continue
        if driver.is_available:
            unassigned_drivers.append(UnassignedDriver(
                name=driver.name,
                status=driver.status.value,
                reason="No van assigned",
            ))

    justify(f"  {len(unassigned_vans)} unassigned vans, {len(unassigned_drivers)} unassigned drivers")

    # ── Step 9: Final validation ──
    justify("Step 9: Final validation")
    conflicts_step9 = validate_assignments(assignments)
    all_conflicts.extend(conflicts_step9)
    justify(f"  {len(conflicts_step9)} validation issues")

    # ── Step 10: Build result ──
    justify("Step 10: Building result")

    stats = ConsolidationStats(
        total_vans=len(van_registry),
        total_drivers=len(driver_registry),
        vans_operational=sum(1 for v in van_registry.values() if v.status == VanStatus.OPERATIONAL),
        vans_vor=vor_count,
        vans_grounded=grounded_count,
        vans_inactive=inactive_count,
        drivers_in=in_count,
        drivers_off=sum(1 for d in driver_registry.values() if d.status == DriverStatus.OFF),
        assignments_accepted=len(assignments),
        assignments_rejected=len(rejected),
        assignments_from_preassign=preassign_count,
        unassigned_vans=len(unassigned_vans),
        unassigned_drivers=len(unassigned_drivers),
        conflicts_critical=sum(1 for c in all_conflicts if c.severity == ConflictSeverity.CRITICAL),
        conflicts_warning=sum(1 for c in all_conflicts if c.severity == ConflictSeverity.WARNING),
        conflicts_info=sum(1 for c in all_conflicts if c.severity == ConflictSeverity.INFO),
    )

    result = ConsolidationResult(
        date=date_str,
        assignments=assignments,
        rejected_assignments=rejected,
        unassigned_vans=unassigned_vans,
        unassigned_drivers=unassigned_drivers,
        conflicts=all_conflicts,
        stats=stats,
        justifications=justifications,
    )

    justify(
        f"=== Done: {stats.assignments_accepted} assignments, "
        f"{stats.conflicts_critical} critical, {stats.conflicts_warning} warnings ==="
    )

    return result


def dry_run() -> dict[str, str]:
    """Validate that all 3 sources are readable. Returns status per source."""
    results = {}

    for label, path in [
        ("Van List DB", VANLIST_DB),
        ("Daily Scale DB", DAILYSCALE_DB),
        ("Fleet Control JSON", FLEETCONTROL_JSON),
    ]:
        if path.exists():
            results[label] = f"OK ({path})"
        else:
            results[label] = f"NOT FOUND ({path})"

    return results
