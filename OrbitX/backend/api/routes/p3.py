from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Query

# P3 modules use bare `adaptive_response.*` imports; ensure backend/ is on sys.path.
BACKEND_DIR = Path(__file__).resolve().parents[2]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from adaptive_response.orchestrator import process_update
from adaptive_response.state_manager import StateManager
from backend.earth_intelligence.prediction.spread import generate_spread_forecasts
from backend.earth_intelligence.risk.geofencing import intersect_forecasts_with_geofences

router = APIRouter()

DATA_ROOT = Path(__file__).resolve().parents[3] / "data" / "02_PROCESSED_DATA"
ORG = DATA_ROOT / "ORGANIZER" / "TRACK2_EARTHWATCH"
FIRMS_CSV = ORG / "firms_thermal_detections_normalized.csv"
GEOFENCES = ORG / "geofences_normalized.geojson"
DB_PATH = Path(__file__).resolve().parents[3] / "data" / "03_MODULE_DATA" / "P03_ALERTBRAIN" / "p03_alerts.sqlite"


def _state_manager() -> StateManager:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    return StateManager(DB_PATH)


def _severity_from_detection(row: dict[str, Any]) -> str:
    conf = str(row.get("confidence_class") or row.get("confidence_raw") or "").lower()
    frp = float(row.get("frp_mw") or 0)
    if conf in {"h", "high"} or frp >= 50:
        return "HIGH"
    if conf in {"n", "nominal", "medium"} or frp >= 10:
        return "MEDIUM"
    return "LOW"


def _load_candidate_detections(limit: int = 20) -> list[dict[str, Any]]:
    if not FIRMS_CSV.exists():
        return []
    rows: list[dict[str, Any]] = []
    with FIRMS_CSV.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            try:
                row["_frp"] = float(row.get("frp_mw") or 0)
                row["_lat"] = float(row["latitude"])
                row["_lon"] = float(row["longitude"])
            except Exception:
                continue
            rows.append(row)
    # Pick high-FRP candidates to make geofence/threat evaluation meaningful.
    rows.sort(key=lambda r: r["_frp"], reverse=True)
    return rows[: max(0, min(limit, 200))]


def _evaluate_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    sm = _state_manager()
    created = 0
    suppressed = 0
    processed = 0
    errors: list[str] = []
    for row in rows:
        incident_id = str(row.get("detection_id") or f"FIRMS-{processed}")
        incident = {
            "incident_id": incident_id,
            "latitude": row["_lat"],
            "longitude": row["_lon"],
            "frp_mean_mw": row.get("_frp"),
            "severity": _severity_from_detection(row),
            "is_simulated": True,
            "source": row.get("satellite") or row.get("source_file"),
            "acq_datetime_utc": row.get("acq_datetime_utc"),
        }
        weather = {"status": "matched", "wind_speed_kmh": 24.0, "wind_bearing_deg": 315.0, "terrain_slope_deg": 10.0, "fuel_dryness_index": 0.5}
        try:
            forecast = generate_spread_forecasts(incident=incident, weather=weather)
        except Exception as e:
            errors.append(f"{incident_id}: forecast error: {e}")
            forecast = {"status": "unavailable", "incident_id": incident_id, "forecasts": []}

        geofence_result: dict[str, Any] = {"intersections": [], "coverage_note": "Geofence file not found"}
        if GEOFENCES.exists():
            try:
                geofence_result = intersect_forecasts_with_geofences(forecast, GEOFENCES)
            except Exception as e:
                geofence_result = {"intersections": [], "coverage_note": f"Intersection error: {e}"}

        # footprint_area_km2 from largest forecast polygon if present
        footprint_area_km2 = None
        try:
            from shapely.geometry import shape
            geoms = [shape(f["geometry"]) for f in forecast.get("forecasts", []) if f.get("geometry")]
            if geoms:
                from shapely.ops import unary_union
                footprint_area_km2 = float(unary_union(geoms).area) * 111.0 * 111.0
        except Exception:
            footprint_area_km2 = None
        incident["footprint_area_km2"] = footprint_area_km2

        try:
            result = process_update(
                incident=incident,
                forecast_result=forecast,
                geofence_result=geofence_result,
                eti_result={"eti_status": "undetermined"},
                state_manager=sm,
            )
            created += int(result.get("alerts_created_count", 0))
            suppressed += int(result.get("duplicates_suppressed", 0))
            processed += 1
        except Exception as e:
            errors.append(f"{incident_id}: process error: {e}")

    return {
        "status": "ok",
        "module": "P3 AlertBrain",
        "processed_incidents": processed,
        "alerts_created": created,
        "duplicates_suppressed": suppressed,
        "total_alerts_stored": len(sm.list_alerts()),
        "geofence_source": str(GEOFENCES) if GEOFENCES.exists() else None,
        "errors": errors[:10],
        "notes": [
            "Real P3 engine used (adaptive_response orchestrator + state manager + dedup).",
            "P2 spread forecasts and geofence intersection computed from processed data.",
            "Geofences are demo/organizer-provided only; ETI undetermined (no URGENT).",
        ],
    }


@router.get("/alerts")
def alerts(incident_id: str | None = Query(None), limit: int = Query(200)):
    sm = _state_manager()
    items = sm.list_alerts(incident_id=incident_id)
    # normalize to frontend-friendly shape while preserving real fields
    out = []
    for a in items[-max(0, min(limit, 1000)):]:
        out.append({
            "alert_id": a.get("alert_id"),
            "incident_id": a.get("incident_id"),
            "alert_type": a.get("trigger"),
            "priority": a.get("severity"),
            "trigger_reason": a.get("explanation"),
            "evidence": a.get("evidence"),
            "affected_zone_ids": a.get("affected_zone_ids", []),
            "created_at_utc": a.get("created_at_utc"),
            "timestamp_utc": a.get("created_at_utc"),
            "status": a.get("status"),
            "acknowledged": a.get("acknowledged", False),
            "previous_state": "No prior alert/state" if a.get("trigger") == "NEW" else "Previous state",
            "new_state": a.get("trigger"),
            "raw": a,
        })
    return {
        "status": "real_engine" if out else "empty",
        "module": "P3 AlertBrain",
        "count": len(out),
        "items": out,
        "storage": str(DB_PATH),
        "notes": [
            "Alerts come from real P3 state machine (evaluate_alerts + dedup + SQLite state).",
            "Use POST /api/p3/evaluate to generate alerts from processed FIRMS + geofences.",
        ],
    }


@router.post("/evaluate")
def evaluate(limit: int = Query(20, ge=1, le=200)):
    rows = _load_candidate_detections(limit=limit)
    if not rows:
        return {"status": "no_data", "module": "P3 AlertBrain", "message": "No processed FIRMS detections found.", "path": str(FIRMS_CSV)}
    return _evaluate_rows(rows)


@router.post("/evaluate-from-p1")
def evaluate_from_p1(limit: int = Query(20, ge=1, le=200)):
    """End-to-end P1->P2->P3: take top P1 cluster incidents and evaluate alerts."""
    try:
        from backend.api.routes import p1 as p1_route
        last = p1_route._LAST_RUN
        if not last or not last.get("incidents"):
            # Auto-run P1 clustering so the chain is end-to-end.
            last = p1_route.run_pipeline(limit=1500, eps_km=5.0, min_samples=3, window_hours=24)
    except Exception as e:
        return {
            "status": "p1_error",
            "module": "P3 AlertBrain",
            "message": f"Could not obtain P1 incidents: {e}",
            "items": [],
        }
    if not last or not last.get("incidents"):
        return {
            "status": "no_p1_incidents",
            "module": "P3 AlertBrain",
            "message": "P1 run produced no incidents.",
            "items": [],
        }
    incidents = (last.get("incidents") or [])[:limit]
    rows: list[dict[str, Any]] = []
    for inc in incidents:
        lat = inc.get("centroid_latitude")
        lon = inc.get("centroid_longitude")
        if lat is None or lon is None:
            continue
        rows.append({
            "detection_id": inc.get("incident_id"),
            "_lat": float(lat),
            "_lon": float(lon),
            "_frp": float(inc.get("mean_frp_mw") or 0),
            "confidence_class": inc.get("confidence_summary") or "nominal",
            "satellite": "P1_CLUSTER",
            "source_file": "P1_on_demand_run",
            "acq_datetime_utc": inc.get("start_time_utc"),
        })
    if not rows:
        return {"status": "no_valid_incidents", "module": "P3 AlertBrain", "message": "P1 run had no incidents with coordinates."}
    result = _evaluate_rows(rows)
    result["source"] = "P1_on_demand_incidents"
    result["p1_config"] = last.get("config")
    result["notes"] = (result.get("notes") or []) + ["Incidents sourced from last P1 on-demand clustering run (P1->P2->P3 chain)."]
    return result
