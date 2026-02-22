"""Read Fleet Control merged_data.json (read-only).

Structure:
  { "vehicles": [ { "reg": "...", "services": [ { "date": "...", "location": "...", ... } ] } ] }

VOR detection:
  A vehicle is currently VOR if its most recent service has location == "VOR Service"
  AND that service date is within `vor_days` of the reference date.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional

log = logging.getLogger(__name__)


@dataclass
class FleetVehicle:
    reg: str
    make: Optional[str]
    model: Optional[str]
    year: Optional[str]
    notes: Optional[str]
    is_vor: bool
    vor_since: Optional[str]     # date of the latest VOR service
    vor_work: Optional[str]      # work description of the latest VOR service
    total_services: int


@dataclass
class FleetControlData:
    vehicles: list[FleetVehicle]
    vor_vehicles: list[FleetVehicle]


def _parse_date(date_str: str) -> Optional[date]:
    """Parse a date string from Fleet Control (YYYY-MM-DD)."""
    try:
        return datetime.strptime(date_str, "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None


def read_fleetcontrol(json_path: Path, reference_date: date, vor_days: int = 90) -> FleetControlData:
    """Read and analyse Fleet Control data.

    Args:
        json_path: Path to merged_data.json
        reference_date: Date to evaluate VOR status against
        vor_days: Maximum age (in days) of a VOR service to be considered active
    """
    if not json_path.exists():
        raise FileNotFoundError(f"Fleet Control JSON not found: {json_path}")

    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    vehicles_raw = data.get("vehicles", [])
    cutoff = reference_date - timedelta(days=vor_days)

    vehicles: list[FleetVehicle] = []
    vor_vehicles: list[FleetVehicle] = []

    for v in vehicles_raw:
        reg = v.get("reg", "").strip().upper()
        if not reg:
            continue

        services = v.get("services", [])

        # Find the latest VOR service
        latest_vor_date: Optional[date] = None
        latest_vor_work: Optional[str] = None
        for svc in services:
            if svc.get("location", "").strip().upper() == "VOR SERVICE":
                svc_date = _parse_date(svc.get("date", ""))
                if svc_date and (latest_vor_date is None or svc_date > latest_vor_date):
                    latest_vor_date = svc_date
                    latest_vor_work = svc.get("work", "")

        # VOR if latest VOR service is within the threshold
        is_vor = latest_vor_date is not None and latest_vor_date >= cutoff

        fv = FleetVehicle(
            reg=reg,
            make=v.get("make"),
            model=v.get("model"),
            year=v.get("year"),
            notes=v.get("notes"),
            is_vor=is_vor,
            vor_since=str(latest_vor_date) if latest_vor_date else None,
            vor_work=latest_vor_work,
            total_services=len(services),
        )
        vehicles.append(fv)
        if is_vor:
            vor_vehicles.append(fv)

    log.info(
        "Fleet Control: %d vehicles, %d currently VOR (cutoff %s)",
        len(vehicles),
        len(vor_vehicles),
        cutoff,
    )

    return FleetControlData(vehicles=vehicles, vor_vehicles=vor_vehicles)
