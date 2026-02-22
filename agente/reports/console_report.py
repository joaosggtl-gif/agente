"""Formatted console report."""

from __future__ import annotations

from agente.models.enums import ConflictSeverity
from agente.models.conflict import ConsolidationResult


def print_summary(result: ConsolidationResult) -> None:
    """Print a concise summary to stdout."""
    s = result.stats
    print()
    print("=" * 60)
    print(f"  DSP Consolidation Report – {result.date}")
    print("=" * 60)
    print()
    print(f"  Vans:    {s.total_vans} total | {s.vans_operational} operational | {s.vans_vor} VOR | {s.vans_grounded} grounded | {s.vans_inactive} inactive")
    print(f"  Drivers: {s.total_drivers} total | {s.drivers_in} IN | {s.drivers_off} OFF")
    print()
    print(f"  Assignments: {s.assignments_accepted} accepted | {s.assignments_rejected} rejected | {s.assignments_from_preassign} from preassign")
    print(f"  Unassigned:  {s.unassigned_vans} vans | {s.unassigned_drivers} drivers")
    print()
    print(f"  Conflicts:   {s.conflicts_critical} CRITICAL | {s.conflicts_warning} WARNING | {s.conflicts_info} INFO")
    print("=" * 60)
    print()


def print_full_report(result: ConsolidationResult) -> None:
    """Print the full detailed report to stdout."""
    print_summary(result)

    # Critical conflicts
    criticals = [c for c in result.conflicts if c.severity == ConflictSeverity.CRITICAL]
    if criticals:
        print("  CRITICAL CONFLICTS")
        print("  " + "-" * 56)
        for c in criticals:
            print(f"  [!] {c.category.value}: {c.message}")
            print(f"      Resolution: {c.resolution}")
        print()

    # Warnings
    warnings = [c for c in result.conflicts if c.severity == ConflictSeverity.WARNING]
    if warnings:
        print("  WARNINGS")
        print("  " + "-" * 56)
        for c in warnings:
            print(f"  [W] {c.category.value}: {c.message}")
        print()

    # Assignments
    if result.assignments:
        print("  VALIDATED ASSIGNMENTS")
        print("  " + "-" * 56)
        print(f"  {'Van':<12} {'Driver':<30} {'Source':<14} {'Warnings'}")
        print(f"  {'---':<12} {'------':<30} {'------':<14} {'--------'}")
        for a in result.assignments:
            warn_str = ", ".join(a.warnings) if a.warnings else "-"
            print(f"  {a.van_registration:<12} {a.driver_name:<30} {a.source:<14} {warn_str}")
        print()

    # Rejected
    if result.rejected_assignments:
        print("  REJECTED ASSIGNMENTS")
        print("  " + "-" * 56)
        for r in result.rejected_assignments:
            print(f"  [X] {r['driver']} -> {r['van']} | Reason: {r['reason']}")
        print()

    # Unassigned vans
    available_vans = [v for v in result.unassigned_vans if v.status == "OPERATIONAL"]
    blocked_vans = [v for v in result.unassigned_vans if v.status != "OPERATIONAL"]
    if available_vans:
        print("  AVAILABLE VANS (no driver)")
        print("  " + "-" * 56)
        for v in available_vans:
            print(f"  [ ] {v.registration}")
        print()
    if blocked_vans:
        print("  BLOCKED VANS")
        print("  " + "-" * 56)
        for v in blocked_vans:
            print(f"  [B] {v.registration:<12} {v.status:<16} {v.reason}")
        print()

    # Unassigned drivers
    if result.unassigned_drivers:
        print("  AVAILABLE DRIVERS (no van)")
        print("  " + "-" * 56)
        for d in result.unassigned_drivers:
            print(f"  [ ] {d.name}")
        print()
