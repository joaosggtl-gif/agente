"""CLI interface: python -m agente [date] [options]"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import date, datetime

from agente.config import OUTPUT_DIR, DEFAULT_VOR_DAYS
from agente.engine.consolidator import consolidate, dry_run
from agente.reports.json_report import write_json_reports, write_justification_log
from agente.reports.console_report import print_summary, print_full_report


def _parse_date(value: str) -> date:
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        raise argparse.ArgumentTypeError(f"Invalid date: {value} (use YYYY-MM-DD)")


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="agente",
        description="DSP Orchestrator – consolidates Van List, Daily Scale and Fleet Control",
    )
    parser.add_argument(
        "date",
        nargs="?",
        type=_parse_date,
        default=None,
        help="Target date (YYYY-MM-DD). Defaults to today.",
    )
    parser.add_argument(
        "--format",
        choices=["full", "summary"],
        default="full",
        help="Console output format (default: full)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate sources without processing",
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose logging and write justification log",
    )
    parser.add_argument(
        "--vor-days",
        type=int,
        default=DEFAULT_VOR_DAYS,
        help=f"VOR threshold in days (default: {DEFAULT_VOR_DAYS})",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default=None,
        help=f"Output directory (default: {OUTPUT_DIR})",
    )

    args = parser.parse_args()

    # Logging
    level = logging.DEBUG if args.verbose else logging.WARNING
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )

    # Dry run
    if args.dry_run:
        print("\nDry Run – Source Validation\n")
        results = dry_run()
        all_ok = True
        for source, status in results.items():
            ok = status.startswith("OK")
            symbol = "[OK]" if ok else "[!!]"
            print(f"  {symbol} {source}: {status}")
            if not ok:
                all_ok = False
        print()
        sys.exit(0 if all_ok else 1)

    # Normal run
    target = args.date or date.today()
    output_dir = args.output_dir or OUTPUT_DIR

    try:
        result = consolidate(target, vor_days=args.vor_days)
    except FileNotFoundError as e:
        print(f"\nError: {e}", file=sys.stderr)
        print("Run with --dry-run to check source availability.\n", file=sys.stderr)
        sys.exit(1)

    # Console output
    if args.format == "summary":
        print_summary(result)
    else:
        print_full_report(result)

    # Write files
    from pathlib import Path
    out = Path(output_dir)
    written = write_json_reports(result, out)
    for p in written:
        print(f"  Written: {p}")

    if args.verbose:
        log_path = write_justification_log(result, out)
        print(f"  Written: {log_path}")

    print()
