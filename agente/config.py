"""Paths and constants for the DSP orchestrator."""

from pathlib import Path

# ── Base directory (parent of the agente/ project) ──
BASE_DIR = Path(__file__).resolve().parent.parent.parent  # …/ClaudeProjects

# ── Source databases (read-only) ──
VANLIST_DB = BASE_DIR / "Van List 2026" / "data" / "vanlist.db"
DAILYSCALE_DB = BASE_DIR / "Driver list" / "data" / "drivers.db"
FLEETCONTROL_JSON = BASE_DIR / "Vans maintanence" / "merged_data.json"

# ── Output directory ──
OUTPUT_DIR = Path(__file__).resolve().parent.parent / "output"

# ── VOR detection: services newer than this many days are considered active VOR ──
DEFAULT_VOR_DAYS = 90
