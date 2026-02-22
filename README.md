# Agente Orquestrador DSP

Read-only orchestrator that consolidates three independent DSP systems into validated daily assignments with conflict detection and justification reports.

## Source Systems

| System | File | Type |
|--------|------|------|
| **Van List** | `Van List 2026/data/vanlist.db` | SQLite – vans, drivers, assignments, preassignments |
| **Daily Scale** | `Driver list/data/drivers.db` | SQLite – daily snapshots with driver availability |
| **Fleet Control** | `Vans maintanence/merged_data.json` | JSON – 69 vehicles with service/VOR history |

All sources are read-only. The orchestrator never modifies them.

## Conflict Hierarchy

| Priority | Source | Rule | Action |
|----------|--------|------|--------|
| 1 | Fleet Control | VOR block | **NEVER** overridable. Assignment rejected. |
| 2 | Van List | GROUNDED / inactive | Respected. Warning if conflict. |
| 3 | Daily Scale | Driver not IN | Warning on assignment. |

## Usage

```bash
python -m agente                       # Today, full report
python -m agente 2026-02-22            # Specific date
python -m agente --format summary      # Concise summary
python -m agente --dry-run             # Validate sources without processing
python -m agente -v                    # Verbose with justification log
python -m agente --vor-days 60         # Custom VOR threshold (default: 90)
```

## Output

Files are written to `output/`:

- `YYYY-MM-DD_consolidated.json` – full result (assignments, blocked, conflicts, stats)
- `YYYY-MM-DD_conflicts.json` – conflicts only
- `YYYY-MM-DD_justification.log` – step-by-step decision log (with `-v`)

## Consolidation Pipeline

1. **Read** the 3 sources
2. **Build unified van registry** – merge by normalised registration
3. **Build unified driver registry** – fuzzy name matching across systems
4. **Evaluate van blocks** – VOR (P1) > GROUNDED/inactive (P2)
5. **Evaluate driver availability** – Daily Scale status
6. **Validate existing assignments** – reject VOR, warn GROUNDED/OFF
7. **Apply preassignments** – for unassigned IN drivers
8. **Collect unassigned** entities
9. **Final validation** – detect duplicates
10. **Build result** with stats and justifications

## Dependencies

Zero external dependencies. Python 3.10+ stdlib only:
`sqlite3`, `json`, `dataclasses`, `enum`, `argparse`, `datetime`, `pathlib`, `logging`

## Tests

```bash
python -m pytest tests/ -v
```

30 tests covering readers, fuzzy matching, blocker logic, and full integration.

## Project Structure

```
agente/
├── agente/
│   ├── cli.py                     # argparse interface
│   ├── config.py                  # paths and constants
│   ├── models/                    # dataclasses and enums
│   ├── readers/                   # vanlist, dailyscale, fleetcontrol
│   ├── engine/                    # consolidator, matcher, blocker, validator
│   ├── reports/                   # JSON and console output
│   └── utils/                     # fuzzy name matching, date helpers
├── tests/
├── output/                        # generated reports (gitignored)
└── pyproject.toml
```
