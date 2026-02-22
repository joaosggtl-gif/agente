"""Tests for readers – verify they can read the actual source files."""

import pytest
from pathlib import Path
from datetime import date

from agente.config import VANLIST_DB, DAILYSCALE_DB, FLEETCONTROL_JSON


class TestSourcesExist:
    def test_vanlist_db_exists(self):
        assert VANLIST_DB.exists(), f"Van List DB not found at {VANLIST_DB}"

    def test_dailyscale_db_exists(self):
        assert DAILYSCALE_DB.exists(), f"Daily Scale DB not found at {DAILYSCALE_DB}"

    def test_fleetcontrol_json_exists(self):
        assert FLEETCONTROL_JSON.exists(), f"Fleet Control JSON not found at {FLEETCONTROL_JSON}"


class TestVanListReader:
    def test_read_vanlist(self):
        from agente.readers.vanlist_reader import read_vanlist
        data = read_vanlist(VANLIST_DB, "2026-02-22")
        assert len(data.vans) > 0
        assert len(data.drivers) > 0
        # Vans should have code field
        assert all(v.code for v in data.vans)

    def test_read_vanlist_preassignments(self):
        from agente.readers.vanlist_reader import read_vanlist
        data = read_vanlist(VANLIST_DB, "2026-02-22")
        # Preassignments may or may not exist, but should not error
        assert isinstance(data.preassignments, list)


class TestDailyScaleReader:
    def test_read_dailyscale(self):
        from agente.readers.dailyscale_reader import read_dailyscale
        data = read_dailyscale(DAILYSCALE_DB, "2026-02-28")
        # There should be a snapshot for the latest date
        assert data.has_snapshot
        assert len(data.driver_entries) > 0

    def test_read_dailyscale_no_snapshot(self):
        from agente.readers.dailyscale_reader import read_dailyscale
        data = read_dailyscale(DAILYSCALE_DB, "1999-01-01")
        assert not data.has_snapshot
        assert len(data.driver_entries) == 0


class TestFleetControlReader:
    def test_read_fleetcontrol(self):
        from agente.readers.fleetcontrol_reader import read_fleetcontrol
        data = read_fleetcontrol(FLEETCONTROL_JSON, date(2026, 2, 22))
        assert len(data.vehicles) == 69
        assert len(data.vor_vehicles) > 0

    def test_vor_detection(self):
        from agente.readers.fleetcontrol_reader import read_fleetcontrol
        data = read_fleetcontrol(FLEETCONTROL_JSON, date(2026, 2, 22), vor_days=90)
        # LD71WWC had VOR on 2026-01-22 — within 90 days of 2026-02-22
        vor_regs = {v.reg for v in data.vor_vehicles}
        assert "LD71WWC" in vor_regs

    def test_old_vor_not_detected(self):
        from agente.readers.fleetcontrol_reader import read_fleetcontrol
        # With vor_days=1, only very recent VOR should show
        data = read_fleetcontrol(FLEETCONTROL_JSON, date(2026, 2, 22), vor_days=1)
        assert len(data.vor_vehicles) < 69
