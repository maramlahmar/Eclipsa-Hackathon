from pathlib import Path

from fastapi import APIRouter, Query

from backend.earth_intelligence.prediction.spread import generate_spread_forecasts
from backend.earth_intelligence.risk.geofencing import intersect_forecasts_with_geofences

router = APIRouter()
GEOFENCES = Path(__file__).resolve().parents[3] / "data" / "01_RAW_DATA" / "08_ORGANIZER_DATA" / "TRACK2_EARTHWATCH" / "geofences_and_uav_depots.json"


@router.get("/alerts")
def alerts(
    incident_id: str = Query("INC-DEMO-001"),
    lat: float = Query(36.712),
    lon: float = Query(4.052),
):
    # Real P2 forecast + real geofence intersection (demo geofences only).
    incident = {"incident_id": incident_id, "latitude": lat, "longitude": lon}
    weather = {"status": "matched", "wind_speed_kmh": 24.0, "wind_bearing_deg": 315.0, "terrain_slope_deg": 10.0, "fuel_dryness_index": 0.5}
    forecast = generate_spread_forecasts(incident=incident, weather=weather)

    intersections = {"intersections": [], "coverage_note": "Geofence file not found"}
    if GEOFENCES.exists():
        try:
            intersections = intersect_forecasts_with_geofences(forecast, GEOFENCES)
        except Exception as e:
            intersections = {"intersections": [], "coverage_note": f"Intersection error: {e}"}

    items = []
    for i, inter in enumerate(intersections.get("intersections", [])[:20]):
        items.append({
            "alert_id": f"ALT-GEO-{i+1:03d}",
            "incident_id": incident_id,
            "alert_type": "THREAT",
            "priority": inter.get("priority", "Medium"),
            "trigger_reason": f"Forecast intersects demo geofence {inter.get('name')}",
            "evidence": {k: v for k, v in inter.items() if k != "intersection_geometry"},
            "previous_state": "No intersection",
            "new_state": "Threatened zone",
        })
    if not items:
        items.append({
            "alert_id": "ALT-DEMO-NEW",
            "incident_id": incident_id,
            "alert_type": "NEW",
            "priority": "Medium",
            "trigger_reason": "Candidate incident detected (real data pipeline pending full event engine).",
            "evidence": {"lat": lat, "lon": lon},
            "previous_state": None,
            "new_state": "New candidate",
        })

    return {
        "status": "real_model_demo_inputs",
        "module": "P3 AlertBrain",
        "items": items,
        "geofence_coverage_note": intersections.get("coverage_note"),
        "limitations": [
            "Uses real spread + real geofence intersection on demo geofences only.",
            "Full event dedup/state-machine alert engine pending wiring.",
        ],
    }
