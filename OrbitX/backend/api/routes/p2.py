from __future__ import annotations

import csv
import json
import os
from datetime import datetime, timezone
from math import hypot
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Query

from backend.earth_intelligence.prediction.spread import generate_spread_forecasts
from backend.earth_intelligence.risk.eti import estimate_eti
from backend.earth_intelligence.risk.geofencing import intersect_forecasts_with_geofences

router = APIRouter()
ROOT = Path(__file__).resolve().parents[3]
ORG = ROOT / "data" / "02_PROCESSED_DATA" / "ORGANIZER" / "TRACK2_EARTHWATCH"
WIND_CSV = ORG / "wind_terrain_grid_normalized.csv"
GEOFENCES = ORG / "geofences_normalized.geojson"
RUNS = ROOT / "data" / "03_MODULE_DATA" / "P02_FIREFUTURE" / "runs"
LATEST_FORECASTS = RUNS / "latest_forecasts.json"


def _atomic_write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _nearest_wind(lat: float, lon: float) -> dict[str, Any] | None:
    if not WIND_CSV.exists():
        return None
    best = None
    best_d = None
    with WIND_CSV.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            try:
                rlat = float(row["latitude"])
                rlon = float(row["longitude"])
            except Exception:
                continue
            d = hypot(rlat - lat, rlon - lon)
            if best_d is None or d < best_d:
                best_d = d
                best = row
    if not best:
        return None
    # rough degree threshold (~2 degrees) to avoid pretending far match is local
    if best_d is not None and best_d > 2.0:
        return {"status": "out_of_coverage", "distance_deg": best_d, "grid_id": best.get("grid_id")}
    return {
        "status": "matched",
        "grid_id": best.get("grid_id"),
        "distance_deg": best_d,
        "wind_speed_kmh": float(best["wind_speed_kmh"]),
        "wind_bearing_deg": float(best["wind_bearing_deg"]),
        "terrain_slope_deg": float(best.get("terrain_slope_deg") or 0.0),
        "fuel_dryness_index": float(best.get("fuel_dryness_index") or 0.0),
        "timestamp_utc": best.get("timestamp_utc"),
        "source_file": best.get("source_file"),
    }


def _weather(lat: float, lon: float, wind_speed_kmh: float, wind_direction_deg: float, slope_pct: float, dryness_index: float, prefer_real: bool = True) -> tuple[dict[str, Any], dict[str, Any]]:
    meta: dict[str, Any] = {"wind_source": "demo_defaults"}
    real = _nearest_wind(lat, lon) if prefer_real else None
    if real and real.get("status") == "matched":
        meta = {"wind_source": "processed_wind_grid", "wind_match": {k: real.get(k) for k in ["grid_id", "distance_deg", "timestamp_utc", "source_file"]}}
        return {
            "status": "matched",
            "wind_speed_kmh": real["wind_speed_kmh"],
            "wind_bearing_deg": real["wind_bearing_deg"],
            "terrain_slope_deg": real.get("terrain_slope_deg", slope_pct),
            "fuel_dryness_index": real.get("fuel_dryness_index", dryness_index),
        }, meta
    if real and real.get("status") == "out_of_coverage":
        meta = {"wind_source": "demo_defaults_out_of_coverage", "wind_match": {k: real.get(k) for k in ["grid_id", "distance_deg"]}}
    return {
        "status": "matched",
        "wind_speed_kmh": wind_speed_kmh,
        "wind_bearing_deg": wind_direction_deg,
        "terrain_slope_deg": slope_pct,
        "fuel_dryness_index": dryness_index,
    }, meta


def _persist(payload: dict[str, Any]) -> str | None:
    try:
        RUNS.mkdir(parents=True, exist_ok=True)
        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        incident = str(payload.get("incident_id") or "unknown").replace("/", "_")
        path = RUNS / f"forecast_{incident}_{ts}.json"
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        latest = RUNS / "latest_forecast.json"
        latest.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return str(path)
    except Exception:
        return None


@router.get("/forecast/{incident_id}")
def forecast(
    incident_id: str,
    lat: float = Query(36.712),
    lon: float = Query(4.052),
    wind_speed_kmh: float = Query(24.0),
    wind_direction_deg: float = Query(315.0),
    slope_pct: float = Query(10.0),
    dryness_index: float = Query(0.5),
    prefer_real_wind: bool = Query(True),
):
    # Real P2 spread model (rule-based, provisional coefficients) per PRD.
    incident = {"incident_id": incident_id, "latitude": lat, "longitude": lon}
    weather, weather_meta = _weather(lat, lon, wind_speed_kmh, wind_direction_deg, slope_pct, dryness_index, prefer_real=prefer_real_wind)
    result = generate_spread_forecasts(incident=incident, weather=weather)
    result["module"] = "P2 FireFuture"
    result["status"] = "real_model"
    result["weather_used"] = weather
    result["weather_meta"] = weather_meta
    # Geofence intersection + ETI (defensible only when intersection exists in horizons)
    geofence_result = {"intersections": [], "coverage_note": "Geofence file not found"}
    if GEOFENCES.exists():
        try:
            geofence_result = intersect_forecasts_with_geofences(result, GEOFENCES)
        except Exception as e:
            geofence_result = {"intersections": [], "coverage_note": f"Intersection error: {e}"}
    result["geofence_intersections"] = geofence_result.get("intersections", [])
    result["geofence_coverage_note"] = geofence_result.get("coverage_note")
    result["eti"] = estimate_eti(geofence_result)
    result["uncertainty"] = {
        "level": "high",
        "reasons": [
            "Rule-based scenario model; coefficients provisional, not calibrated.",
            "Wind/terrain may be demo or nearest-grid approximation.",
            "ETI is a coarse horizon interval only when intersection exists; otherwise undetermined.",
        ],
    }
    result["limitations"] = [
        "Rule-based scenario model; coefficients provisional, not calibrated.",
        "ETI may be undetermined when required inputs are missing or no horizon intersection exists.",
    ]
    result["artifact_path"] = _persist(result)
    return result


@router.post("/forecast-from-p1")
def forecast_from_p1(
    limit: int = Query(10, ge=1, le=100),
    wind_speed_kmh: float = Query(24.0),
    wind_direction_deg: float = Query(315.0),
    slope_pct: float = Query(10.0),
    dryness_index: float = Query(0.5),
    prefer_real_wind: bool = Query(True),
):
    """End-to-end P1->P2: generate spread forecasts for top P1 cluster incidents."""
    try:
        from backend.api.routes import p1 as p1_route
        last = p1_route._LAST_RUN
        if not last or not last.get("incidents"):
            # Read the persisted P01 run instead of re-clustering: P2 must never
            # trigger a second DBSCAN pass over the same observations.
            persisted = p1_route.incidents(limit=100)
            last = {"incidents": persisted.get("items", []), "config": persisted.get("config")}
    except Exception as e:
        return {"status": "p1_error", "module": "P2 FireFuture", "message": f"Could not obtain P1 incidents: {e}", "items": []}
    if not last.get("incidents"):
        return {
            "status": "p1_missing",
            "module": "P2 FireFuture",
            "message": "No persisted P01 run. Call POST /api/p1/run first.",
            "items": [],
        }

    incidents = (last.get("incidents") or [])[:limit]
    items: list[dict[str, Any]] = []
    errors: list[str] = []
    for inc in incidents:
        lat = inc.get("centroid_latitude") or inc.get("latitude")
        lon = inc.get("centroid_longitude") or inc.get("longitude")
        if lat is None or lon is None:
            continue
        incident = {"incident_id": inc.get("incident_id"), "latitude": float(lat), "longitude": float(lon)}
        weather, weather_meta = _weather(float(lat), float(lon), wind_speed_kmh, wind_direction_deg, slope_pct, dryness_index, prefer_real=prefer_real_wind)
        try:
            res = generate_spread_forecasts(incident=incident, weather=weather)
            res["module"] = "P2 FireFuture"
            res["source"] = "P1_on_demand_incident"
            res["p1_observation_count"] = inc.get("observation_count")
            res["p1_mean_frp_mw"] = inc.get("positive_frp_median_mw") or inc.get("mean_frp_mw")
            res["weather_used"] = weather
            res["weather_meta"] = weather_meta
            geofence_result = {"intersections": [], "coverage_note": "Geofence file not found"}
            if GEOFENCES.exists():
                try:
                    geofence_result = intersect_forecasts_with_geofences(res, GEOFENCES)
                except Exception as e:
                    geofence_result = {"intersections": [], "coverage_note": f"Intersection error: {e}"}
            res["geofence_intersections"] = geofence_result.get("intersections", [])
            res["geofence_coverage_note"] = geofence_result.get("coverage_note")
            res["eti"] = estimate_eti(geofence_result)
            res["artifact_path"] = _persist(res)
            items.append(res)
        except Exception as e:
            errors.append(f"{incident.get('incident_id')}: {e}")

    payload = {
        "status": "ok",
        "module": "P2 FireFuture",
        "source": "P1_on_demand_incidents",
        "generated_at_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "p1_config": last.get("config") if isinstance(last, dict) else None,
        "count": len(items),
        "items": items,
        "errors": errors[:10],
        "limitations": [
            "Rule-based scenario model; coefficients provisional, not calibrated.",
            "Wind uses nearest processed grid when available; otherwise demo defaults.",
            "ETI is a coarse horizon interval only when intersection exists; otherwise undetermined.",
        ],
    }
    try:
        _atomic_write_json(LATEST_FORECASTS, payload)
    except Exception as exc:
        payload["persistence_error"] = str(exc)
    return payload


@router.get("/forecasts/latest")
def latest_forecasts():
    """Read the last P1->P2 forecast batch without recomputing the model."""
    if not LATEST_FORECASTS.exists():
        return {
            "status": "no_forecast",
            "module": "P2 FireFuture",
            "count": 0,
            "items": [],
            "message": "No persisted P2 forecast batch. Run POST /api/p2/forecast-from-p1 first.",
        }
    data = json.loads(LATEST_FORECASTS.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        return data
    return {"status": "invalid_forecast", "module": "P2 FireFuture", "count": 0, "items": []}
