"""Step 9: Final validation – detect duplicates and inconsistencies."""

from __future__ import annotations

import logging
from collections import Counter

from agente.models.enums import ConflictCategory, ConflictSeverity
from agente.models.assignment import ValidatedAssignment
from agente.models.conflict import Conflict

log = logging.getLogger(__name__)


def validate_assignments(assignments: list[ValidatedAssignment]) -> list[Conflict]:
    """Detect duplicate van or driver assignments."""
    conflicts: list[Conflict] = []

    van_counts = Counter(a.van_registration for a in assignments)
    driver_counts = Counter(a.driver_name for a in assignments)

    for van_reg, count in van_counts.items():
        if count > 1:
            conflicts.append(Conflict(
                category=ConflictCategory.DUPLICATE,
                severity=ConflictSeverity.CRITICAL,
                entity=van_reg,
                message=f"Van {van_reg} assigned {count} times",
                source="validation",
                resolution="DUPLICATE detected – manual review required",
            ))
            log.error("DUPLICATE VAN: %s assigned %d times", van_reg, count)

    for driver_name, count in driver_counts.items():
        if count > 1:
            conflicts.append(Conflict(
                category=ConflictCategory.DUPLICATE,
                severity=ConflictSeverity.CRITICAL,
                entity=driver_name,
                message=f"Driver {driver_name} assigned {count} times",
                source="validation",
                resolution="DUPLICATE detected – manual review required",
            ))
            log.error("DUPLICATE DRIVER: %s assigned %d times", driver_name, count)

    return conflicts
