from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Body, Query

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


_FIRMS_BY_ID: dict[str, dict[str, Any]] | None = None

def _firms_lookup() -> dict[str, dict[str, Any]]:
    global _FIRMS_BY_ID
    if _FIRMS_BY_ID is not None:
        return _FIRMS_BY_ID
    out: dict[str, dict[str, Any]] = {}
    if FIRMS_CSV.exists():
        with FIRMS_CSV.open(encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                did = str(row.get("detection_id") or "")
                if not did:
                    continue
                try:
                    lat = float(row["latitude"]); lon = float(row["longitude"])
                except Exception:
                    lat = None; lon = None
                try:
                    frp = float(row["frp_mw"]) if row.get("frp_mw") not in (None, "") else None
                except Exception:
                    frp = None
                out[did] = {
                    "detection_id": did,
                    "latitude": lat,
                    "longitude": lon,
                    "acq_datetime_utc": row.get("acq_datetime_utc"),
                    "satellite": row.get("satellite"),
                    "confidence_class": row.get("confidence_class"),
                    "confidence_raw": row.get("confidence_raw"),
                    "frp_mw": frp,
                    "source_file": row.get("source_file"),
                    "source_row_number": row.get("source_row_number"),
                }
    _FIRMS_BY_ID = out
    return out


def _resolve_alert_location(alert: dict[str, Any]) -> dict[str, Any]:
    # Resolve real coordinates/provenance for an alert. No invented coordinates.
    incident = alert.get("incident") or {}
    lat = alert.get("latitude") if alert.get("latitude") is not None else incident.get("latitude")
    lon = alert.get("longitude") if alert.get("longitude") is not None else incident.get("longitude")
    evidence = alert.get("evidence") or {}
    if isinstance(evidence, dict):
        lat = lat if lat is not None else evidence.get("latitude")
        lon = lon if lon is not None else evidence.get("longitude")
    source = alert.get("source") or incident.get("source") or (evidence.get("source") if isinstance(evidence, dict) else None)
    observation = None
    incident_id = str(alert.get("incident_id") or "")
    # FIRMS direct alert (legacy/non-canonical) - resolve original observation by detection_id
    if incident_id.startswith("FIRMS-"):
        observation = _firms_lookup().get(incident_id)
        if observation:
            lat = lat if lat is not None else observation.get("latitude")
            lon = lon if lon is not None else observation.get("longitude")
            source = source or observation.get("source_file") or "FIRMS"
    # P1 incident - resolve canonical incident centroid (do not confuse with FIRMS point)
    p1 = None
    if (lat is None or lon is None) and incident_id.startswith("P01-"):
        try:
            p1_path = Path(__file__).resolve().parents[3] / "data" / "03_MODULE_DATA" / "P01_FIREFINGERPRINT" / "runs" / "latest_incidents.json"
            if p1_path.exists():
                payload = json.loads(p1_path.read_text(encoding="utf-8"))
                rows = payload.get("items") or payload.get("incidents") or []
                for r in rows:
                    if str(r.get("incident_id")) == incident_id:
                        p1 = r
                        break
        except Exception:
            p1 = None
        if p1:
            lat = lat if lat is not None else p1.get("latitude") or p1.get("centroid_latitude")
            lon = lon if lon is not None else p1.get("longitude") or p1.get("centroid_longitude")
            source = source or "P01 incident"
    return {
        "latitude": lat,
        "longitude": lon,
        "source": source,
        "firms_observation": observation,
        "p1_incident_ref": {"incident_id": incident_id, "latitude": p1.get("latitude") or p1.get("centroid_latitude"), "longitude": p1.get("longitude") or p1.get("centroid_longitude")} if p1 else None,
    }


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
            "source_file": row.get("source_file"),
            "acq_datetime_utc": row.get("acq_datetime_utc"),
            "observation_count": row.get("observation_count"),
            "start_time_utc": row.get("acq_datetime_utc"),
        }
        weather = {"status": "demo_assumption", "source": "no_real_per_incident_weather_wired", "wind_speed_kmh": 24.0, "wind_bearing_deg": 315.0, "terrain_slope_deg": 10.0, "fuel_dryness_index": 0.5, "note": "Default assumptions (not measured). Real per-incident weather integration required for weather-driven urgency."}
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
        "canonical": False,
        "warning": "Legacy FIRMS-row evaluation (non-canonical incident IDs). Prefer /api/p3/evaluate-from-p1 or /api/p3/evaluate-incident for canonical P1 incident linkage.",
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


def _shape_alert(a: dict[str, Any], previous: dict[str, Any] | None = None) -> dict[str, Any]:
    incident = a.get("incident") or {}
    loc = _resolve_alert_location(a)
    lat = loc.get("latitude")
    lon = loc.get("longitude")
    prev_state = "NO_PRIOR_ALERT" if a.get("trigger") == "NEW" else (previous.get("trigger") if previous else "PREVIOUS_STATE_RECORDED")
    obs = loc.get("firms_observation") or {}
    return {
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
        "acknowledged_at_utc": a.get("acknowledged_at_utc"),
        "acknowledged_by": a.get("acknowledged_by"),
        "latitude": lat,
        "longitude": lon,
        "observation_count": a.get("observation_count") or incident.get("observation_count"),
        "source": loc.get("source") or a.get("source") or incident.get("source"),
        "acq_datetime_utc": (obs.get("acq_datetime_utc") if obs else None) or incident.get("acq_datetime_utc") or a.get("acq_datetime_utc"),
        "satellite": (obs.get("satellite") if obs else None) or incident.get("satellite"),
        "confidence": (obs.get("confidence_class") if obs else None) or incident.get("confidence_class"),
        "frp_mw": (obs.get("frp_mw") if obs else None) or incident.get("frp_mean_mw"),
        "firms_observation_id": (obs.get("detection_id") if obs else None),
        "source_file": (obs.get("source_file") if obs else None) or incident.get("source_file"),
        "source_row_number": (obs.get("source_row_number") if obs else None),
        "p1_incident_ref": loc.get("p1_incident_ref"),
        "previous_state": prev_state,
        "new_state": a.get("trigger"),
        "raw": a,
    }


@router.get("/history")
def history(incident_id: str | None = Query(None), limit: int = Query(200)):
    sm = _state_manager()
    return {
        "status": "ok",
        "module": "P3 AlertBrain",
        "incident_id": incident_id,
        "items": sm.list_events(incident_id=incident_id, limit=max(0, min(limit, 2000))),
        "storage": str(DB_PATH),
    }


@router.get("/alerts")
def alerts(incident_id: str | None = Query(None), limit: int = Query(200)):
    sm = _state_manager()
    items = sm.list_alerts(incident_id=incident_id)
    sliced = items[-max(0, min(limit, 1000)):]
    # build previous-state lookup per incident
    by_incident: dict[str, dict[str, Any] | None] = {}
    out = []
    for a in sliced:
        iid = str(a.get("incident_id") or "")
        prev = by_incident.get(iid)
        out.append(_shape_alert(a, previous=prev))
        by_incident[iid] = a
    return {
        "status": "real_engine" if out else "empty",
        "module": "P3 AlertBrain",
        "count": len(out),
        "items": out,
        "storage": str(DB_PATH),
        "notes": [
            "Alerts come from real P3 state machine (evaluate_alerts + dedup + SQLite state).",
            "Use POST /api/p3/evaluate-from-p1 or /api/p3/evaluate-incident for canonical P1 incident linkage.",
        ],
    }


@router.post("/alerts/{alert_id}/acknowledge")
def acknowledge_alert(alert_id: str, actor: str = Query("EOC_OPERATOR")):
    sm = _state_manager()
    item = sm.acknowledge_alert(alert_id, actor=actor)
    if not item:
        return {"status": "not_found", "alert_id": alert_id}
    return {"status": "ok", "item": _shape_alert(item)}


# --- Public warning workflow (human approval required; no auto-send) ---

def _provider_status():
    # No SMS/push provider configured in this repo. Do not fake delivery.
    return {
        "configured": False,
        "provider": None,
        "status": "NOT_CONFIGURED",
        "message": "No SMS/public-warning provider configured. External integration required before any real citizen messaging.",
        "delivery_tracking": "UNAVAILABLE",
    }


@router.get("/public-warnings")
def list_public_warnings(incident_id: str | None = Query(None), alert_id: str | None = Query(None), limit: int = Query(200)):
    sm = _state_manager()
    return {"status": "ok", "items": sm.list_public_warnings(incident_id=incident_id, alert_id=alert_id, limit=limit), "provider": _provider_status()}


@router.post("/public-warnings")
def create_public_warning(payload: dict[str, Any] = Body(default={})): 
    sm = _state_manager()
    msg = str((payload or {}).get("message") or "").strip()
    if not msg:
        return {"status": "error", "message": "message is required"}
    item = sm.create_public_warning(payload or {})
    return {"status": "ok", "item": item, "provider": _provider_status()}


@router.post("/public-warnings/{warning_id}/approve")
def approve_public_warning(warning_id: str, payload: dict[str, Any] = Body(default={})): 
    p = payload or {}
    actor = str(p.get("actor") or "EOC_SUPERVISOR").strip() or "EOC_SUPERVISOR"
    note = p.get("note")
    sm = _state_manager()
    item = sm.approve_public_warning(warning_id, actor=actor, note=note)
    if not item:
        return {"status": "not_found", "warning_id": warning_id}
    return {"status": "ok", "item": item, "provider": _provider_status()}


@router.post("/public-warnings/{warning_id}/broadcast")
def broadcast_public_warning(warning_id: str, payload: dict[str, Any] = Body(default={})): 
    p = payload or {}
    actor = str(p.get("actor") or "EOC_SUPERVISOR").strip() or "EOC_SUPERVISOR"
    channel = p.get("channel")
    sm = _state_manager()
    res = sm.mark_warning_broadcast(warning_id, actor=actor, channel=channel)
    if res.get("error") == "not_found":
        return {"status": "not_found", "warning_id": warning_id}
    if res.get("error") == "approval_required":
        return {"status": "approval_required", "item": res.get("item"), "provider": _provider_status(), "message": "Human approval is required before any public warning broadcast."}
    # provider_not_configured - never fake send
    return {"status": "provider_not_configured", "item": res.get("item"), "provider": _provider_status(), "message": "Broadcast blocked: no SMS/public-warning provider configured. No message was sent."}


@router.post("/evaluate")
def evaluate(limit: int = Query(20, ge=1, le=200)):
    rows = _load_candidate_detections(limit=limit)
    if not rows:
        return {"status": "no_data", "module": "P3 AlertBrain", "message": "No processed FIRMS detections found.", "path": str(FIRMS_CSV)}
    return _evaluate_rows(rows)


def _p1_incidents(limit: int = 20) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    try:
        from backend.api.routes import p1 as p1_route
        last = p1_route._LAST_RUN
        if not last or not last.get("incidents"):
            last = p1_route.run_pipeline(limit=1500, eps_km=5.0, min_samples=3, window_hours=24)
    except Exception:
        return [], None
    return (last.get("incidents") or [])[:limit], last


@router.post("/evaluate-incident")
def evaluate_incident(incident_id: str = Query(...), limit: int = Query(20, ge=1, le=200)):
    """Evaluate P3 alerts for a specific canonical P1 incident (P1->P2->P3)."""
    incidents, last = _p1_incidents(limit=max(limit, 50))
    match = next((inc for inc in incidents if str(inc.get("incident_id")) == str(incident_id)), None)
    if match is None:
        # try direct run if not in cached list
        try:
            from backend.api.routes import p1 as p1_route
            last = p1_route.run_pipeline(limit=1500, eps_km=5.0, min_samples=3, window_hours=24)
            incidents = (last.get("incidents") or [])
            match = next((inc for inc in incidents if str(inc.get("incident_id")) == str(incident_id)), None)
        except Exception:
            match = None
    if match is None:
        return {"status": "not_found", "module": "P3 AlertBrain", "message": f"P1 incident {incident_id} not found.", "incident_id": incident_id}
    lat = match.get("centroid_latitude") or match.get("latitude")
    lon = match.get("centroid_longitude") or match.get("longitude")
    if lat is None or lon is None:
        return {"status": "missing_coordinates", "module": "P3 AlertBrain", "incident_id": incident_id}
    row = {
        "detection_id": match.get("incident_id"),
        "_lat": float(lat), "_lon": float(lon),
        "_frp": float(match.get("mean_frp_mw") or match.get("positive_frp_median_mw") or 0),
        "confidence_class": match.get("confidence_summary") or "nominal",
        "satellite": "P1_CLUSTER", "source_file": "P1_on_demand_run",
        "acq_datetime_utc": match.get("start_time_utc") or match.get("end_time_utc"),
        "observation_count": match.get("observation_count") or match.get("cluster_node_count"),
    }
    result = _evaluate_rows([row])
    result["source"] = "P1_canonical_incident"
    result["incident_id"] = incident_id
    return result


@router.post("/evaluate-from-p1")
def evaluate_from_p1(limit: int = Query(20, ge=1, le=200)):
    """End-to-end P1->P2->P3: take top P1 cluster incidents and evaluate alerts."""
    incidents, last = _p1_incidents(limit=limit)
    if not incidents:
        return {"status": "no_p1_incidents", "module": "P3 AlertBrain", "message": "No P1 incidents available.", "items": []}
    rows: list[dict[str, Any]] = []
    for inc in incidents:
        lat = inc.get("centroid_latitude") or inc.get("latitude")
        lon = inc.get("centroid_longitude") or inc.get("longitude")
        if lat is None or lon is None:
            continue
        rows.append({
            "detection_id": inc.get("incident_id"),
            "_lat": float(lat),
            "_lon": float(lon),
            "_frp": float(inc.get("mean_frp_mw") or inc.get("positive_frp_median_mw") or 0),
            "confidence_class": inc.get("confidence_summary") or "nominal",
            "satellite": "P1_CLUSTER",
            "source_file": "P1_on_demand_run",
            "acq_datetime_utc": inc.get("start_time_utc"),
        })
    if not rows:
        return {"status": "no_valid_incidents", "module": "P3 AlertBrain", "message": "P1 run had no incidents with coordinates."}
    result = _evaluate_rows(rows)
    result["source"] = "P1_on_demand_incidents"
    result["p1_config"] = (last or {}).get("config")
    result["notes"] = (result.get("notes") or []) + ["Incidents sourced from last P1 on-demand clustering run (P1->P2->P3 chain)."]
    return result


@router.post("/simulate-progression")
def simulate_progression(limit: int = Query(3, ge=1, le=10)):
    """Demo-safe progression: NEW -> ESCALATION/EXPANSION/THREAT using real P3 engine and real P1 incidents."""
    incidents, last = _p1_incidents(limit=limit)
    if not incidents:
        return {"status": "no_p1_incidents", "module": "P3 AlertBrain", "message": "No P1 incidents available."}
    sm = _state_manager()
    created = 0
    suppressed = 0
    processed = 0
    details = []
    weather = {"status": "demo_assumption", "source": "no_real_per_incident_weather_wired", "wind_speed_kmh": 24.0, "wind_bearing_deg": 315.0, "terrain_slope_deg": 10.0, "fuel_dryness_index": 0.5, "note": "Default assumptions (not measured). Real per-incident weather integration required for weather-driven urgency."}
    for inc in incidents:
        lat = inc.get("centroid_latitude") or inc.get("latitude")
        lon = inc.get("centroid_longitude") or inc.get("longitude")
        if lat is None or lon is None:
            continue
        base_id = str(inc.get("incident_id"))
        base = {
            "incident_id": base_id,
            "latitude": float(lat),
            "longitude": float(lon),
            "frp_mean_mw": float(inc.get("mean_frp_mw") or inc.get("positive_frp_median_mw") or 10.0),
            "severity": "MEDIUM",
            "footprint_area_km2": 0.5,
            "is_simulated": True,
            "source": "P1_CLUSTER",
            "acq_datetime_utc": inc.get("start_time_utc"),
        }
        # Step 1: NEW
        try:
            r1 = process_update(incident=base, forecast_result={"status":"unavailable","incident_id":base_id,"forecasts":[]}, geofence_result={"intersections":[]}, eti_result={"eti_status":"undetermined"}, state_manager=sm)
            created += int(r1.get("alerts_created_count",0)); suppressed += int(r1.get("duplicates_suppressed",0)); processed += 1
        except Exception:
            pass
        # Step 2: ESCALATION/EXPANSION (+THREAT if intersects geofence)
        updated = dict(base)
        updated["severity"] = "HIGH"
        updated["frp_mean_mw"] = float(base["frp_mean_mw"]) * 1.6
        updated["footprint_area_km2"] = float(base["footprint_area_km2"]) * 2.0
        try:
            forecast = generate_spread_forecasts(incident=updated, weather=weather)
        except Exception:
            forecast = {"status":"unavailable","incident_id":base_id,"forecasts":[]}
        geofence_result = {"intersections": [], "coverage_note": "Geofence file not found"}
        if GEOFENCES.exists():
            try:
                geofence_result = intersect_forecasts_with_geofences(forecast, GEOFENCES)
            except Exception as e:
                geofence_result = {"intersections": [], "coverage_note": f"Intersection error: {e}"}
        try:
            r2 = process_update(incident=updated, forecast_result=forecast, geofence_result=geofence_result, eti_result={"eti_status":"undetermined"}, state_manager=sm)
            created += int(r2.get("alerts_created_count",0)); suppressed += int(r2.get("duplicates_suppressed",0))
            details.append({"incident_id": base_id, "step1_created": r1.get("alerts_created_count",0), "step2_created": r2.get("alerts_created_count",0), "threatened_zones": geofence_result.get("intersections", []) and [i.get("zone_id") for i in geofence_result.get("intersections", [])]})
        except Exception as e:
            details.append({"incident_id": base_id, "error": str(e)})
    return {
        "status": "ok",
        "module": "P3 AlertBrain",
        "processed_incidents": processed,
        "alerts_created": created,
        "duplicates_suppressed": suppressed,
        "total_alerts_stored": len(sm.list_alerts()),
        "details": details,
        "notes": [
            "Real P3 engine progression demo (NEW -> ESCALATION/EXPANSION/THREAT when applicable).",
            "No URGENT is generated because ETI is undetermined (defensible rule).",
            "Alerts are deduped by fingerprint; repeated runs do not duplicate identical events.",
        ],
    }
