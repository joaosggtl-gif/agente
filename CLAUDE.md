# CLAUDE.md – Agente Orquestrador DSP

## Project Overview

**Agente** is a read-only orchestrator that consolidates three independent DSP (Dispatch Service Provider) systems into validated daily van-driver assignments with conflict detection and justification reports.

- **Language:** Python 3.10+ (stdlib only for core; Flask optional for dashboard)
- **Version:** 1.0.0
- **Entry point:** `python -m agente`

## Quick Reference

```bash
# Run consolidation for today
python -m agente

# Run for a specific date
python -m agente 2026-02-22

# Summary output
python -m agente --format summary

# Dry-run (validate sources only)
python -m agente --dry-run

# Verbose mode with justification log
python -m agente -v

# Auto-assign drivers before consolidation
python -m agente --auto-assign 2026-02-22

# Launch web dashboard (requires flask)
python -m agente --dashboard --port 8080

# Run tests
python -m pytest tests/ -v
```

## Repository Structure

```
agente/                          # Main package
├── __init__.py                  # Package version (__version__)
├── __main__.py                  # Entry point (python -m agente)
├── cli.py                       # CLI argument parsing (argparse)
├── config.py                    # Path constants & defaults
├── models/                      # Dataclasses & enums
│   ├── enums.py                 # VanStatus, DriverStatus, BlockReason, ConflictCategory, ConflictSeverity
│   ├── van.py                   # UnifiedVan
│   ├── driver.py                # UnifiedDriver
│   ├── assignment.py            # ValidatedAssignment, UnassignedVan, UnassignedDriver
│   └── conflict.py              # Conflict, ConsolidationStats, ConsolidationResult
├── readers/                     # Data source readers (read-only)
│   ├── vanlist_reader.py        # Van List SQLite reader
│   ├── dailyscale_reader.py     # Daily Scale SQLite reader
│   └── fleetcontrol_reader.py   # Fleet Control JSON reader
├── engine/                      # Core consolidation logic
│   ├── consolidator.py          # Main 10-step pipeline
│   ├── matcher.py               # Build unified van/driver registries
│   ├── blocker.py               # Van blocks & driver availability
│   ├── validator.py             # Duplicate detection
│   └── auto_assigner.py         # Auto-assign vans to drivers (DB write)
├── utils/                       # Utility functions
│   ├── name_matcher.py          # Fuzzy name matching & registration normalization
│   └── date_utils.py            # Custom DSP week calculation
├── reports/                     # Output generators
│   ├── json_report.py           # JSON file output
│   └── console_report.py        # Console formatting
└── dashboard/                   # Optional Flask web dashboard
    ├── app.py                   # Flask routes & API
    └── templates/index.html     # Dashboard UI
tests/                           # Test suite (pytest)
├── test_readers.py              # Source file & reader tests
├── test_matcher.py              # Name matching & normalization tests
├── test_blocker.py              # Van block & driver availability tests
├── test_consolidator.py         # Integration tests (full pipeline)
└── test_auto_assigner.py        # Van filtering & sorting tests
pyproject.toml                   # Project metadata & pytest config
```

## Architecture

### Three Data Sources

| Source | Format | Path (from config.py) | Access |
|--------|--------|-----------------------|--------|
| Van List 2026 | SQLite | `Van List 2026/data/vanlist.db` | Read-only |
| Daily Scale | SQLite | `Driver list/data/drivers.db` | Read-only |
| Fleet Control | JSON | `Vans maintanence/merged_data.json` | Read-only |

### 10-Step Consolidation Pipeline (`engine/consolidator.py`)

1. Read 3 data sources via readers
2. Build unified van registry (merge by normalized registration)
3. Build unified driver registry (fuzzy name matching across sources)
4. Evaluate van blocks (P1 VOR > P2 GROUNDED > P3 missing)
5. Evaluate driver availability (map Daily Scale status to enum)
6. Validate existing Van List assignments (reject VOR, warn GROUNDED/OFF)
7. Apply preassignments (for unassigned IN drivers)
8. Collect unassigned entities
9. Final validation (detect duplicate van/driver assignments)
10. Build result with stats and justifications

### Conflict Priority Hierarchy

| Priority | Source | Condition | Severity | Action |
|----------|--------|-----------|----------|--------|
| P1 | Fleet Control | VOR block | CRITICAL | Reject — never overridable |
| P2 | Van List | GROUNDED / inactive | WARNING | Accept with warning |
| P3 | Daily Scale | Driver not IN | WARNING | Accept with warning |

### Data Flow

```
Readers → Matcher (unified registries) → Blocker (blocks/availability)
  → Consolidator (assignment validation) → Validator (dedup)
  → Reports (JSON / console / log)
```

## Code Conventions

### Naming
- **Modules:** `snake_case` (e.g., `vanlist_reader.py`, `name_matcher.py`)
- **Classes:** `PascalCase` (e.g., `UnifiedVan`, `ConsolidationResult`)
- **Functions:** `snake_case` (e.g., `build_van_registry`, `normalize_registration`)
- **Constants:** `UPPER_CASE` (e.g., `VANLIST_DB`, `DEFAULT_VOR_DAYS`)
- **Private:** leading underscore (e.g., `_parse_date`, `_make_van`)

### Imports
- Stdlib first, then project imports
- Use `from __future__ import annotations` for forward references
- Explicit `__all__` exports in `models/__init__.py`

### Data Models
- All models are `@dataclass` with type hints
- Field defaults via `field(default_factory=list)`
- Computed values as `@property` (e.g., `is_available`, `has_warnings`)
- `to_dict()` methods for JSON serialization

### Type Hints
- Full type annotations on all functions and return types
- Use modern generics: `list[str]`, `dict[str, UnifiedVan]`, `Optional[T]`

### Database Access
- SQLite opened with `mode=ro` (read-only URI) in all readers
- `sqlite3.Row` factory for dict-like row access
- Explicit column selection — never `SELECT *`
- **Exception:** `auto_assigner.py` opens the DB in write mode (the only module that modifies data)

### Logging
- `logging.getLogger(__name__)` in each module
- `log.info()` for milestones, `log.debug()` for details, `log.warning()` for conflicts
- Controlled by `-v` CLI flag (DEBUG vs WARNING)

### Error Handling
- `FileNotFoundError` for missing source files
- `ValueError` for invalid dates or data
- Try/finally for resource cleanup (DB connections)

## Testing

### Run Tests

```bash
python -m pytest tests/ -v
```

### Test Patterns

- **Framework:** pytest, 36 tests across 5 files
- **Organization:** test classes grouped by module (e.g., `TestVanListReader`, `TestEvaluateVanBlocks`)
- **Integration tests** use real source databases with known date `2026-02-22`
- **Unit tests** use helper factories (e.g., `_make_van()`) and hand-built registries
- **No mocking** — tests run against actual data files

### What Tests Cover
- Source file existence and reader parsing
- Name matching strategies (exact, prefix, token-based)
- Registration normalization
- Van block evaluation (VOR, GROUNDED, FLEET_ONLY)
- Driver availability resolution
- Full consolidation pipeline (VOR respected, no duplicates, stats consistency)
- Auto-assigner van filtering and sorting

## Dependencies

- **Core:** Zero external dependencies (Python stdlib only)
- **Dashboard:** `flask>=3.0` — install via `pip install "agente[dashboard]"`
- **Testing:** `pytest`

## Output Files

Generated in `output/` (gitignored):
- `YYYY-MM-DD_consolidated.json` — full result with assignments, blocks, conflicts, stats
- `YYYY-MM-DD_conflicts.json` — conflicts only with severity levels
- `YYYY-MM-DD_justification.log` — step-by-step decision audit trail (verbose mode only)

## Key Design Decisions

1. **Read-only by default** — the consolidator never writes to source databases; only `--auto-assign` writes
2. **Zero dependencies** — core uses only Python stdlib for portability and minimal supply chain risk
3. **Conflict hierarchy is strict** — VOR (P1) is never overridable; data integrity over convenience
4. **Fuzzy name matching** — drivers appear with different name formats across systems; matching uses a 3-strategy cascade (exact → last+first prefix → token-based)
5. **All decisions are logged** — the justification system records every accept/reject/warning for auditability

## Common Tasks

### Adding a new reader
1. Create `agente/readers/new_reader.py` with a function returning a dataclass
2. Add its path constant to `config.py`
3. Wire it into `consolidator.py` step 1
4. Add tests in `tests/test_readers.py`

### Adding a new conflict type
1. Add the category to `ConflictCategory` enum in `models/enums.py`
2. Create `Conflict` instances in the relevant engine module
3. They will automatically flow into reports via `ConsolidationResult.conflicts`

### Modifying the consolidation pipeline
- All logic lives in `engine/consolidator.py:consolidate()`
- Steps are sequential and numbered — add new steps by inserting at the right position
- Each step should append to the `conflicts` and `justifications` lists
