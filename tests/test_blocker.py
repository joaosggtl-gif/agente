"""Tests for the blocker module."""

import pytest

from agente.models.enums import VanStatus, DriverStatus
from agente.models.van import UnifiedVan
from agente.models.driver import UnifiedDriver
from agente.engine.blocker import evaluate_van_blocks, evaluate_driver_availability


class TestEvaluateVanBlocks:
    def test_vor_sets_status(self):
        registry = {
            "LC71FHM": UnifiedVan(
                registration="LC71FHM",
                fleet_vor=True,
                fleet_vor_date="2025-11-06",
                sources=["vanlist", "fleet"],
            ),
        }
        evaluate_van_blocks(registry)
        assert registry["LC71FHM"].status == VanStatus.VOR_BLOCKED

    def test_fleet_only_conflict(self):
        registry = {
            "XX99ZZZ": UnifiedVan(
                registration="XX99ZZZ",
                sources=["fleet"],
            ),
        }
        conflicts = evaluate_van_blocks(registry)
        assert registry["XX99ZZZ"].status == VanStatus.FLEET_ONLY
        assert len(conflicts) == 1
        assert "FLEET_ONLY" in conflicts[0].resolution

    def test_operational_by_default(self):
        registry = {
            "AB12CDE": UnifiedVan(
                registration="AB12CDE",
                sources=["vanlist", "fleet"],
            ),
        }
        evaluate_van_blocks(registry)
        assert registry["AB12CDE"].status == VanStatus.OPERATIONAL


class TestEvaluateDriverAvailability:
    def test_in_driver(self):
        registry = {
            "john doe": UnifiedDriver(
                name="John Doe",
                scale_status_raw="In",
                sources=["vanlist", "scale"],
            ),
        }
        evaluate_driver_availability(registry, has_snapshot=True)
        assert registry["john doe"].status == DriverStatus.AVAILABLE_IN

    def test_off_driver(self):
        registry = {
            "jane smith": UnifiedDriver(
                name="Jane Smith",
                scale_status_raw="OFF",
                sources=["vanlist", "scale"],
            ),
        }
        evaluate_driver_availability(registry, has_snapshot=True)
        assert registry["jane smith"].status == DriverStatus.OFF

    def test_no_snapshot_data(self):
        registry = {
            "bob test": UnifiedDriver(
                name="Bob Test",
                sources=["vanlist"],
            ),
        }
        conflicts = evaluate_driver_availability(registry, has_snapshot=True)
        assert registry["bob test"].status == DriverStatus.NO_SCALE_DATA
        assert len(conflicts) == 1
