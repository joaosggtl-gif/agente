"""Web dashboard for the DSP Orchestrator."""

from __future__ import annotations

import sqlite3
from datetime import date, datetime

from flask import Flask, jsonify, render_template, request

from agente.config import VANLIST_DB, DAILYSCALE_DB, FLEETCONTROL_JSON, DEFAULT_VOR_DAYS
from agente.engine.consolidator import consolidate, dry_run
from agente.readers.fleetcontrol_reader import read_fleetcontrol
from agente.readers.vanlist_reader import read_vanlist
from agente.readers.dailyscale_reader import read_dailyscale
from agente.utils.name_matcher import normalize_registration


def create_app() -> Flask:
    app = Flask(__name__)

    @app.route("/")
    def index():
        return render_template("index.html")

    @app.route("/api/consolidation")
    def api_consolidation():
        date_str = request.args.get("date")
        vor_days = request.args.get("vor_days", DEFAULT_VOR_DAYS, type=int)

        if date_str:
            try:
                target = datetime.strptime(date_str, "%Y-%m-%d").date()
            except ValueError:
                return jsonify({"error": f"Invalid date: {date_str}"}), 400
        else:
            target = date.today()

        try:
            result = consolidate(target, vor_days=vor_days)
        except FileNotFoundError as e:
            return jsonify({"error": str(e)}), 500

        data = result.to_dict()

        # Build assignment lookups for cross-referencing
        assigned_by_driver = {}
        assigned_by_van = {}
        for a in data["assignments"]:
            assigned_by_driver[a["driver"].strip().lower()] = a["van"]
            assigned_by_van[normalize_registration(a["van"])] = a["driver"]

        # Enrich with fleet vehicle details
        try:
            fleet_data = read_fleetcontrol(FLEETCONTROL_JSON, target, vor_days)
            data["fleet_vehicles"] = [
                {
                    "reg": v.reg,
                    "make": v.make,
                    "model": v.model,
                    "year": v.year,
                    "is_vor": v.is_vor,
                    "vor_since": v.vor_since,
                    "vor_work": v.vor_work,
                    "total_services": v.total_services,
                }
                for v in fleet_data.vehicles
            ]
        except FileNotFoundError:
            data["fleet_vehicles"] = []

        # Enrich with complete driver list from Daily Scale
        try:
            scale_data = read_dailyscale(DAILYSCALE_DB, target.isoformat())
            data["all_drivers"] = [
                {
                    "name": e.name,
                    "status": e.status_raw or "Unknown",
                    "assigned_van": assigned_by_driver.get(e.name.strip().lower()),
                }
                for e in scale_data.driver_entries
            ]
        except Exception:
            data["all_drivers"] = []

        # Enrich with complete van list from Van List
        try:
            vanlist_data = read_vanlist(VANLIST_DB, target.isoformat())
            data["all_vans"] = [
                {
                    "code": v.code,
                    "description": v.description,
                    "operational_status": v.operational_status or "Active",
                    "active": v.active,
                    "assigned_driver": assigned_by_van.get(normalize_registration(v.code)),
                }
                for v in vanlist_data.vans
            ]
        except Exception:
            data["all_vans"] = []

        data["generated_at"] = datetime.now().isoformat(timespec="seconds")
        return jsonify(data)

    @app.route("/api/dates")
    def api_dates():
        """Return dates that have assignment data and/or snapshots."""
        assignment_dates = []
        snapshot_dates = []
        try:
            conn = sqlite3.connect(f"file:{VANLIST_DB}?mode=ro", uri=True)
            rows = conn.execute(
                "SELECT DISTINCT assignment_date FROM daily_assignments ORDER BY assignment_date DESC"
            ).fetchall()
            assignment_dates = [r[0] for r in rows]
            conn.close()
        except Exception:
            pass
        try:
            conn = sqlite3.connect(f"file:{DAILYSCALE_DB}?mode=ro", uri=True)
            rows = conn.execute(
                "SELECT DISTINCT date FROM snapshots ORDER BY date DESC"
            ).fetchall()
            snapshot_dates = [r[0] for r in rows]
            conn.close()
        except Exception:
            pass
        best = assignment_dates[0] if assignment_dates else (snapshot_dates[0] if snapshot_dates else None)
        return jsonify({
            "assignment_dates": assignment_dates,
            "snapshot_dates": snapshot_dates,
            "recommended": best,
        })

    @app.route("/api/auto-assign", methods=["POST"])
    def api_auto_assign():
        """Run auto-assign for the given date."""
        from agente.engine.auto_assigner import auto_assign

        body = request.get_json(silent=True) or {}
        date_str = body.get("date")
        vor_days = body.get("vor_days", DEFAULT_VOR_DAYS)

        if not date_str:
            return jsonify({"error": "date is required"}), 400
        try:
            target = datetime.strptime(date_str, "%Y-%m-%d").date()
        except ValueError:
            return jsonify({"error": f"Invalid date: {date_str}"}), 400

        try:
            result = auto_assign(target, vor_days=vor_days)
        except (FileNotFoundError, ValueError) as e:
            return jsonify({"error": str(e)}), 500

        return jsonify({
            "date": result.date,
            "total_in_drivers": result.total_in_drivers,
            "total_available_vans": result.total_available_vans,
            "total_assigned": result.total_assigned,
            "auto_registered_count": result.auto_registered_count,
            "assigned": [
                {
                    "van": p.van_code,
                    "driver": p.driver_name,
                    "employee_id": p.driver_employee_id,
                    "auto_registered": p.auto_registered,
                }
                for p in result.assigned
            ],
        })

    @app.route("/api/sources")
    def api_sources():
        results = dry_run()
        sources = []
        for name, status in results.items():
            ok = status.startswith("OK")
            sources.append({"name": name, "status": status, "ok": ok})
        return jsonify(sources)

    return app


def run_dashboard(host: str = "127.0.0.1", port: int = 5000, debug: bool = False) -> None:
    """Launch the dashboard server."""
    app = create_app()
    print(f"\n  Agente Dashboard: http://{host}:{port}\n")
    app.run(host=host, port=port, debug=debug)
