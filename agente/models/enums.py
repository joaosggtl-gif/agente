"""Enums used across the orchestrator."""

from enum import Enum


class VanStatus(str, Enum):
    OPERATIONAL = "OPERATIONAL"
    GROUNDED = "GROUNDED"
    VOR_BLOCKED = "VOR_BLOCKED"
    INACTIVE = "INACTIVE"
    FLEET_ONLY = "FLEET_ONLY"       # exists only in Fleet Control
    VANLIST_ONLY = "VANLIST_ONLY"    # exists only in Van List


class DriverStatus(str, Enum):
    AVAILABLE_IN = "AVAILABLE_IN"
    OFF = "OFF"
    OFFICE = "OFFICE"
    OTHER_UNAVAILABLE = "OTHER_UNAVAILABLE"
    NO_SCALE_DATA = "NO_SCALE_DATA"
    UNKNOWN = "UNKNOWN"


class BlockReason(str, Enum):
    VOR_BLOCKED = "VOR_BLOCKED"
    GROUNDED_INTERNAL = "GROUNDED_INTERNAL"
    INACTIVE = "INACTIVE"
    DRIVER_NOT_IN = "DRIVER_NOT_IN"


class ConflictCategory(str, Enum):
    SECURITY_BLOCK = "SECURITY_BLOCK"   # VOR van assigned
    DATA_MISMATCH = "DATA_MISMATCH"     # van in one system but not another
    SCHEDULE_CONFLICT = "SCHEDULE_CONFLICT"  # driver not IN but assigned
    DUPLICATE = "DUPLICATE"             # van or driver assigned twice
    PREASSIGN_BLOCKED = "PREASSIGN_BLOCKED"  # preassignment to VOR/grounded van


class ConflictSeverity(str, Enum):
    CRITICAL = "CRITICAL"
    WARNING = "WARNING"
    INFO = "INFO"
