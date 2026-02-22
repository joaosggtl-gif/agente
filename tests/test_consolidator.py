"""Integration tests for the consolidation pipeline."""

import pytest
from datetime import date

from agente.engine.consolidator import consolidate, dry_run


class TestDryRun:
    def test_dry_run_all_sources(self):
        results = dry_run()
        assert "Van List DB" in results
        assert "Daily Scale DB" in results
        assert "Fleet Control JSON" in results
        # All should be OK in our dev environment
        for source, status in results.items():
            assert status.startswith("OK"), f"{source}: {status}"


class TestConsolidate:
    def test_consolidation_runs(self):
        """Test that consolidation runs without error for a date with data."""
        # Use a date that should have assignments in vanlist
        result = consolidate(date(2026, 2, 22))
        assert result.date == "2026-02-22"
        assert result.stats.total_vans > 0
        assert result.stats.total_drivers > 0

    def test_vor_blocks_respected(self):
        """VOR vans should never appear in accepted assignments."""
        result = consolidate(date(2026, 2, 22))
        # Get VOR regs from conflicts
        vor_regs = set()
        for c in result.conflicts:
            if c.category.value == "SECURITY_BLOCK":
                vor_regs.add(c.entity)
        # No accepted assignment should use a VOR van
        for a in result.assignments:
            assert a.van_registration not in vor_regs, (
                f"VOR van {a.van_registration} found in accepted assignments"
            )

    def test_no_duplicate_assignments(self):
        """No van or driver should be assigned twice."""
        result = consolidate(date(2026, 2, 22))
        van_regs = [a.van_registration for a in result.assignments]
        driver_names = [a.driver_name for a in result.assignments]
        assert len(van_regs) == len(set(van_regs)), "Duplicate van in assignments"
        assert len(driver_names) == len(set(driver_names)), "Duplicate driver in assignments"

    def test_stats_consistency(self):
        """Stats should be internally consistent."""
        result = consolidate(date(2026, 2, 22))
        s = result.stats
        assert s.assignments_accepted == len(result.assignments)
        assert s.assignments_rejected == len(result.rejected_assignments)
        assert s.unassigned_vans == len(result.unassigned_vans)
        assert s.unassigned_drivers == len(result.unassigned_drivers)
