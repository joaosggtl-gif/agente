"""JSON report output."""

from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path

from agente.models.conflict import ConsolidationResult

log = logging.getLogger(__name__)


def write_json_reports(result: ConsolidationResult, output_dir: Path) -> list[Path]:
    """Write consolidated JSON and conflicts JSON to output_dir.

    Returns list of paths written.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    date_str = result.date

    # Full consolidated report
    consolidated_path = output_dir / f"{date_str}_consolidated.json"
    with open(consolidated_path, "w", encoding="utf-8") as f:
        json.dump(result.to_dict(), f, indent=2, ensure_ascii=False)
    written.append(consolidated_path)
    log.info("Written: %s", consolidated_path)

    # Conflicts-only report
    conflicts_path = output_dir / f"{date_str}_conflicts.json"
    conflicts_data = {
        "date": date_str,
        "generated_at": datetime.now().isoformat(),
        "total": len(result.conflicts),
        "critical": result.stats.conflicts_critical,
        "warning": result.stats.conflicts_warning,
        "info": result.stats.conflicts_info,
        "conflicts": [c.to_dict() for c in result.conflicts],
    }
    with open(conflicts_path, "w", encoding="utf-8") as f:
        json.dump(conflicts_data, f, indent=2, ensure_ascii=False)
    written.append(conflicts_path)
    log.info("Written: %s", conflicts_path)

    return written


def write_justification_log(result: ConsolidationResult, output_dir: Path) -> Path:
    """Write the justification log to output_dir."""
    output_dir.mkdir(parents=True, exist_ok=True)
    log_path = output_dir / f"{result.date}_justification.log"
    timestamp = datetime.now().isoformat()

    with open(log_path, "w", encoding="utf-8") as f:
        f.write(f"Justification Log – Generated {timestamp}\n")
        f.write("=" * 60 + "\n\n")
        for line in result.justifications:
            f.write(line + "\n")

    log.info("Written: %s", log_path)
    return log_path
