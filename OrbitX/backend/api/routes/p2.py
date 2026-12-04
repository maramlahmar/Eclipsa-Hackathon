from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query

from backend.earth_intelligence.prediction.spread import generate_spread_forecasts

router = APIRouter()


def _weather(wind_speed_kmh: float, wind_direction_deg: float, slope_pct: float, dryness_index: float) -> dict[str, Any]:
    return {
        "status": "matched",
        "wind_speed_kmh": wind_speed_kmh,
        "wind_bearing_deg": wind_direction_deg,
        "terrain_slope_deg": slope_pct,
        "fuel_dryness_index": dryness_index,
    }


@router.get("/forecast/{incident_id}")
def forecast(
    incident_id: str,
    lat: float = Query(36.712),
    lon: float = Query(4.052),
    wind_speed_kmh: float = Query(24.0),
    wind_direction_deg: float = Query(315.0),
    slope_pct: float = Query(10.0),
    dryness_index: float = Query(0.5),
):
    # Real P2 spread model (rule-based, provisional coefficients) per PRD.
    incident = {"incident_id": incident_id, "latitude": lat, "longitude": lon}
    weather = _weather(wind_speed_kmh, wind_direction_deg, slope_pct, dryness_index)
    result = generate_spread_forecasts(incident=incident, weather=weather)
    result["module"] = "P2 FireFuture"
    result["status"] = "real_model_demo_inputs"
    result["limitations"] = [
        "Rule-based scenario model; coefficients provisional, not calibrated.",
        "ETI may be undetermined when required inputs are missing.",
    ]
    return result


@router.post("/forecast-from-p1")
def forecast_from_p1(
    limit: int = Query(10, ge=1, le=100),
    wind_speed_kmh: float = Query(24.0),
    wind_direction_deg: float = Query(315.0),
    slope_pct: float = Query(10.0),
    dryness_index: float = Query(0.5),
):
    """End-to-end P1->P2: generate spread forecasts for top P1 cluster incidents."""
    try:
        from backend.api.routes import p1 as p1_route
        last = p1_route._LAST_RUN
        if not last or not last.get("incidents"):
            last = p1_route.run_pipeline(limit=1500, eps_km=5.0, min_samples=3, window_hours=24)
    except Exception as e:
        return {"status": "p1_error", "module": "P2 FireFuture", "message": f"Could not obtain P1 incidents: {e}", "items": []}

    incidents = (last.get("incidents") or [])[:limit]
    weather = _weather(wind_speed_kmh, wind_direction_deg, slope_pct, dryness_index)
    items: list[dict[str, Any]] = []
    errors: list[str] = []
    for inc in incidents:
        lat = inc.get("centroid_latitude")
        lon = inc.get("centroid_longitude")
        if lat is None or lon is None:
            continue
        incident = {"incident_id": inc.get("incident_id"), "latitude": float(lat), "longitude": float(lon)}
        try:
            res = generate_spread_forecasts(incident=incident, weather=weather)
            res["module"] = "P2 FireFuture"
            res["source"] = "P1_on_demand_incident"
            res["p1_observation_count"] = inc.get("observation_count")
            res["p1_mean_frp_mw"] = inc.get("mean_frp_mw")
            items.append(res)
        except Exception as e:
            errors.append(f"{incident.get('incident_id')}: {e}")

    return {
        "status": "ok",
        "module": "P2 FireFuture",
        "source": "P1_on_demand_incidents",
        "p1_config": last.get("config") if isinstance(last, dict) else None,
        "count": len(items),
        "items": items,
        "errors": errors[:10],
        "limitations": [
            "Rule-based scenario model; coefficients provisional, not calibrated.",
            "Inputs are demo weather assumptions; ETI may be undetermined.",
        ],
    }
