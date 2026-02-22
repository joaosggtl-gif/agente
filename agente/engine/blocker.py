"""Step 4 & 5: Evaluate van blocks and driver availability."""

from __future__ import annotations

import logging
from typing import Optional

from agente.models.enums import VanStatus, DriverStatus, ConflictCategory, ConflictSeverity
from agente.models.van import UnifiedVan
from agente.models.driver import UnifiedDriver
from agente.models.conflict import Conflict
from agente.engine.matcher import resolve_driver_status

log = logging.getLogger(__name__)


def evaluate_van_blocks(
    van_registry: dict[str, UnifiedVan],
) -> list[Conflict]:
    """Step 4: Apply van block hierarchy (P1 Fleet VOR > P2 Van List GROUNDED/inactive).

    Mutates van.status in place. Returns any conflicts generated.
    """
    conflicts: list[Conflict] = []

    for reg, van in van_registry.items():
        # P1: VOR from Fleet Control — NEVER overridable
        if van.fleet_vor:
            van.status = VanStatus.VOR_BLOCKED
            log.info("VOR BLOCK: %s (since %s – %s)", reg, van.fleet_vor_date, van.fleet_vor_work)
            continue

        # P2: GROUNDED in Van List
        if van.vanlist_id is not None:
            op_status = (van.vanlist_description or "")  # not used; use operational_status
            if not van.vanlist_active:
                van.status = VanStatus.INACTIVE
                log.info("INACTIVE: %s (Van List inactive)", reg)
                continue

            # Check operational_status — comes from the vanlist schema
            # We read it into vanlist_code already, but operational_status is separate
            # It's stored in the UnifiedVan as the initial status mapping
            # Actually we need to check the raw operational_status from vanlist reader
            # This was stored during build_van_registry — we don't have it directly.
            # But we DO set it here based on the Van List data.

        # Fleet-only van (no Van List record)
        if "fleet" in van.sources and "vanlist" not in van.sources:
            van.status = VanStatus.FLEET_ONLY
            conflicts.append(Conflict(
                category=ConflictCategory.DATA_MISMATCH,
                severity=ConflictSeverity.INFO,
                entity=reg,
                message=f"Van {reg} exists in Fleet Control but not in Van List",
                source="fleet",
                resolution="Flagged as FLEET_ONLY – not available for assignment",
            ))
            continue

        # Van List-only van (no Fleet Control record)
        if "vanlist" in van.sources and "fleet" not in van.sources:
            van.status = VanStatus.VANLIST_ONLY
            conflicts.append(Conflict(
                category=ConflictCategory.DATA_MISMATCH,
                severity=ConflictSeverity.INFO,
                entity=reg,
                message=f"Van {reg} exists in Van List but not in Fleet Control",
                source="vanlist",
                resolution="Flagged as VANLIST_ONLY – may still be assigned",
            ))
            # Don't skip; VANLIST_ONLY vans can still be operational

    return conflicts


def apply_vanlist_operational_status(
    van_registry: dict[str, UnifiedVan],
    vanlist_vans: list,
) -> list[Conflict]:
    """Apply GROUNDED/inactive status from Van List data.

    Called after evaluate_van_blocks so VOR takes priority.
    """
    from agente.utils.name_matcher import normalize_registration

    conflicts: list[Conflict] = []

    # Build a quick lookup from vanlist raw data
    for v in vanlist_vans:
        reg = normalize_registration(v.code)
        uv = van_registry.get(reg)
        if uv is None:
            continue
        # VOR already takes priority
        if uv.status == VanStatus.VOR_BLOCKED:
            continue
        if not v.active:
            uv.status = VanStatus.INACTIVE
        elif v.operational_status and v.operational_status.upper() == "GROUNDED":
            uv.status = VanStatus.GROUNDED
            log.info("GROUNDED: %s (Van List operational_status)", reg)

    return conflicts


def evaluate_driver_availability(
    driver_registry: dict[str, UnifiedDriver],
    has_snapshot: bool,
) -> list[Conflict]:
    """Step 5: Evaluate driver availability from Daily Scale.

    Mutates driver.status in place. Returns any conflicts generated.
    """
    conflicts: list[Conflict] = []

    for key, driver in driver_registry.items():
        if "scale" in driver.sources and driver.scale_status_raw is not None:
            driver.status = resolve_driver_status(driver.scale_status_raw)
        elif has_snapshot:
            # Snapshot exists but driver not in it
            driver.status = DriverStatus.NO_SCALE_DATA
            conflicts.append(Conflict(
                category=ConflictCategory.DATA_MISMATCH,
                severity=ConflictSeverity.WARNING,
                entity=driver.name,
                message=f"Driver {driver.name} not found in Daily Scale snapshot",
                source="scale",
                resolution="Marked as NO_SCALE_DATA – assignment allowed with warning",
            ))
        else:
            # No snapshot at all
            driver.status = DriverStatus.NO_SCALE_DATA

    return conflicts
