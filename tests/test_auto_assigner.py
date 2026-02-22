"""Tests for the auto_assigner module."""

import pytest

from agente.readers.vanlist_reader import VanRow
from agente.engine.auto_assigner import build_available_vans
from agente.utils.name_matcher import normalize_registration


def _make_van(id: int, code: str, active: bool = True, op_status: str | None = None) -> VanRow:
    return VanRow(id=id, code=code, description=None, operational_status=op_status, active=active)


class TestBuildAvailableVans:
    """Test that build_available_vans filters and sorts correctly."""

    def test_vor_vans_excluded(self):
        vans = [
            _make_van(1, "AB12CDE"),
            _make_van(2, "VOR1VAN"),
            _make_van(3, "XY34FGH"),
        ]
        vor_regs = {normalize_registration("VOR1VAN")}
        fleet_regs = {normalize_registration(v.code) for v in vans}

        result = build_available_vans(vans, vor_regs, fleet_regs)
        result_codes = [v.code for v in result]

        assert "VOR1VAN" not in result_codes
        assert "AB12CDE" in result_codes
        assert "XY34FGH" in result_codes

    def test_grounded_vans_excluded(self):
        vans = [
            _make_van(1, "AB12CDE"),
            _make_van(2, "GR0UNDED", op_status="GROUNDED"),
            _make_van(3, "XY34FGH"),
        ]
        vor_regs: set[str] = set()
        fleet_regs = {normalize_registration(v.code) for v in vans}

        result = build_available_vans(vans, vor_regs, fleet_regs)
        result_codes = [v.code for v in result]

        assert "GR0UNDED" not in result_codes
        assert len(result) == 2

    def test_inactive_vans_excluded(self):
        vans = [
            _make_van(1, "AB12CDE"),
            _make_van(2, "INACTIV", active=False),
        ]
        vor_regs: set[str] = set()
        fleet_regs = {normalize_registration(v.code) for v in vans}

        result = build_available_vans(vans, vor_regs, fleet_regs)
        result_codes = [v.code for v in result]

        assert "INACTIV" not in result_codes
        assert len(result) == 1

    def test_fleet_vans_sorted_before_vanlist_only(self):
        vans = [
            _make_van(1, "VL_ONLY1"),   # vanlist-only
            _make_van(2, "FLEET_A"),     # in fleet
            _make_van(3, "VL_ONLY2"),   # vanlist-only
            _make_van(4, "FLEET_B"),     # in fleet
        ]
        vor_regs: set[str] = set()
        fleet_regs = {
            normalize_registration("FLEET_A"),
            normalize_registration("FLEET_B"),
        }

        result = build_available_vans(vans, vor_regs, fleet_regs)
        result_codes = [v.code for v in result]

        # Fleet vans should come first
        assert result_codes == ["FLEET_A", "FLEET_B", "VL_ONLY1", "VL_ONLY2"]

    def test_empty_vans_list(self):
        result = build_available_vans([], set(), set())
        assert result == []

    def test_all_vans_blocked(self):
        vans = [
            _make_van(1, "VOR_VAN"),
            _make_van(2, "GND_VAN", op_status="GROUNDED"),
            _make_van(3, "OFF_VAN", active=False),
        ]
        vor_regs = {normalize_registration("VOR_VAN")}
        fleet_regs = {normalize_registration(v.code) for v in vans}

        result = build_available_vans(vans, vor_regs, fleet_regs)
        assert len(result) == 0
