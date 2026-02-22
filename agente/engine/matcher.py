"""Cross-system matching: build unified van and driver registries."""

from __future__ import annotations

import logging
from typing import Optional

from agente.models.enums import VanStatus, DriverStatus
from agente.models.van import UnifiedVan
from agente.models.driver import UnifiedDriver
from agente.readers.vanlist_reader import VanListData
from agente.readers.dailyscale_reader import DailyScaleData
from agente.readers.fleetcontrol_reader import FleetControlData
from agente.utils.name_matcher import normalize_registration, fuzzy_match_name

log = logging.getLogger(__name__)


def build_van_registry(
    vanlist: VanListData,
    fleet: FleetControlData,
    scale: DailyScaleData,
) -> dict[str, UnifiedVan]:
    """Step 2: Build unified van registry keyed by normalised registration."""
    registry: dict[str, UnifiedVan] = {}

    # Van List vans
    for v in vanlist.vans:
        reg = normalize_registration(v.code)
        if not reg:
            continue
        uv = registry.get(reg)
        if uv is None:
            uv = UnifiedVan(registration=reg)
            registry[reg] = uv
        uv.vanlist_id = v.id
        uv.vanlist_code = v.code
        uv.vanlist_description = v.description
        uv.vanlist_active = v.active
        if "vanlist" not in uv.sources:
            uv.sources.append("vanlist")

    # Fleet Control vehicles
    for fv in fleet.vehicles:
        reg = normalize_registration(fv.reg)
        if not reg:
            continue
        uv = registry.get(reg)
        if uv is None:
            uv = UnifiedVan(registration=reg)
            registry[reg] = uv
        uv.fleet_id = fv.reg
        uv.fleet_make = fv.make
        uv.fleet_model = fv.model
        uv.fleet_year = fv.year
        uv.fleet_vor = fv.is_vor
        uv.fleet_vor_date = fv.vor_since
        uv.fleet_vor_work = fv.vor_work
        if "fleet" not in uv.sources:
            uv.sources.append("fleet")

    # Daily Scale vans (match by plate)
    for sv in scale.vans:
        plate = normalize_registration(sv.plate) if sv.plate else None
        if plate and plate in registry:
            uv = registry[plate]
            uv.scale_van_number = sv.van_number
            uv.scale_plate = sv.plate
            if "scale" not in uv.sources:
                uv.sources.append("scale")
        elif sv.van_number:
            # Try matching van_number directly as a registration
            reg_try = normalize_registration(sv.van_number)
            if reg_try and reg_try in registry:
                uv = registry[reg_try]
                uv.scale_van_number = sv.van_number
                uv.scale_plate = sv.plate
                if "scale" not in uv.sources:
                    uv.sources.append("scale")

    log.info("Unified van registry: %d vans", len(registry))
    return registry


def build_driver_registry(
    vanlist: VanListData,
    scale: DailyScaleData,
) -> dict[str, UnifiedDriver]:
    """Step 3: Build unified driver registry keyed by canonical name (lowercase)."""
    registry: dict[str, UnifiedDriver] = {}

    # Van List drivers (canonical)
    vanlist_names: list[str] = []
    for d in vanlist.drivers:
        key = d.name.strip().lower()
        if not key:
            continue
        vanlist_names.append(d.name.strip())
        ud = UnifiedDriver(
            name=d.name.strip(),
            vanlist_id=d.id,
            vanlist_employee_id=d.employee_id,
            vanlist_active=d.active,
        )
        ud.sources.append("vanlist")
        registry[key] = ud

    # Daily Scale driver entries (fuzzy match to Van List)
    for entry in scale.driver_entries:
        scale_name = entry.name.strip()
        if not scale_name:
            continue

        # Try fuzzy match against Van List names
        matched_name = fuzzy_match_name(scale_name, vanlist_names)
        if matched_name:
            key = matched_name.strip().lower()
            ud = registry.get(key)
            if ud:
                ud.scale_name = scale_name
                ud.scale_status_raw = entry.status_raw
                if "scale" not in ud.sources:
                    ud.sources.append("scale")
                continue

        # No match — create a scale-only driver
        key = scale_name.lower()
        if key in registry:
            ud = registry[key]
            ud.scale_name = scale_name
            ud.scale_status_raw = entry.status_raw
            if "scale" not in ud.sources:
                ud.sources.append("scale")
        else:
            ud = UnifiedDriver(
                name=scale_name,
                scale_name=scale_name,
                scale_status_raw=entry.status_raw,
            )
            ud.sources.append("scale")
            registry[key] = ud

    log.info("Unified driver registry: %d drivers", len(registry))
    return registry


def resolve_driver_status(entry_status_raw: Optional[str]) -> DriverStatus:
    """Map a raw Daily Scale status string to a DriverStatus enum."""
    if entry_status_raw is None:
        return DriverStatus.NO_SCALE_DATA
    s = entry_status_raw.strip().lower()
    if s == "in":
        return DriverStatus.AVAILABLE_IN
    if s == "off":
        return DriverStatus.OFF
    if s in ("office",):
        return DriverStatus.OFFICE
    if s == "":
        return DriverStatus.UNKNOWN
    return DriverStatus.OTHER_UNAVAILABLE
