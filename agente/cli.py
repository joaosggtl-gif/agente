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
        "--auto-assign",
        action="store_true",
        help="Auto-assign vans to all IN drivers before consolidation",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default=None,
        help=f"Output directory (default: {OUTPUT_DIR})",
    )
    parser.add_argument(
        "--dashboard",
        action="store_true",
        help="Launch web dashboard (requires flask)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=5000,
        help="Dashboard port (default: 5000)",
    )
    parser.add_argument(
        "--host",
        type=str,
        default="127.0.0.1",
        help="Dashboard host (default: 127.0.0.1)",
    )

    args = parser.parse_args()

    # Logging
    level = logging.DEBUG if args.verbose else logging.WARNING
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )

    # Dashboard
    if args.dashboard:
        try:
            from agente.dashboard.app import run_dashboard
        except ImportError:
            print('Flask required. Install: pip install "agente[dashboard]" or pip install flask')
            sys.exit(1)
        run_dashboard(host=args.host, port=args.port, debug=args.verbose)
        return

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

    # Auto-assign (writes to DB before consolidation reads it)
    if args.auto_assign:
        from agente.engine.auto_assigner import auto_assign

        try:
            aa_result = auto_assign(target, vor_days=args.vor_days)
        except (FileNotFoundError, ValueError) as e:
            print(f"\nAuto-assign error: {e}", file=sys.stderr)
            sys.exit(1)

        print(f"\n  Auto-Assign for {aa_result.date}")
        print(f"  IN drivers: {aa_result.total_in_drivers}  |  "
              f"Available vans: {aa_result.total_available_vans}  |  "
              f"Assigned: {aa_result.total_assigned}")
        if aa_result.auto_registered_count:
            print(f"  Auto-registered drivers: {aa_result.auto_registered_count}")
        print()
        if aa_result.assigned:
            print(f"  {'#':<4} {'Van':<12} {'Driver':<30} {'Emp ID':<12} {'Note'}")
            print(f"  {'─'*4} {'─'*12} {'─'*30} {'─'*12} {'─'*10}")
            for i, pair in enumerate(aa_result.assigned, 1):
                note = "auto-reg" if pair.auto_registered else ""
                print(f"  {i:<4} {pair.van_code:<12} {pair.driver_name:<30} "
                      f"{pair.driver_employee_id:<12} {note}")
            print()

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
