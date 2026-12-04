from fastapi import APIRouter, Query

from backend.earth_intelligence.prediction.spread import generate_spread_forecasts

router = APIRouter()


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
    weather = {
        "status": "matched",
        "wind_speed_kmh": wind_speed_kmh,
        "wind_bearing_deg": wind_direction_deg,
        "terrain_slope_deg": slope_pct,
        "fuel_dryness_index": dryness_index,
    }
    result = generate_spread_forecasts(incident=incident, weather=weather)
    result["module"] = "P2 FireFuture"
    result["status"] = "real_model_demo_inputs"
    result["limitations"] = [
        "Rule-based scenario model; coefficients provisional, not calibrated.",
        "ETI may be undetermined when required inputs are missing.",
    ]
    return result
