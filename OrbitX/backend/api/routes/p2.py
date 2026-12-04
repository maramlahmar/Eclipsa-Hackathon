from fastapi import APIRouter

router = APIRouter()

@router.get("/forecast/{incident_id}")
def forecast(incident_id: str):
    # Contract-shaped mock until P2 module is pushed.
    return {
        "status": "mock",
        "module": "P2 FireFuture",
        "incident_id": incident_id,
        "horizons": [
            {"horizon_h": 1, "area_km2": 2.4, "confidence": "low", "threatened_geofences": [], "estimated_time_of_impact_hours": None},
            {"horizon_h": 3, "area_km2": 5.7, "confidence": "low", "threatened_geofences": ["demo-zone-1"], "estimated_time_of_impact_hours": None},
            {"horizon_h": 6, "area_km2": 9.1, "confidence": "low", "threatened_geofences": ["demo-zone-1", "demo-zone-2"], "estimated_time_of_impact_hours": None},
        ],
        "inputs": {"wind": "simulated", "terrain": "unavailable", "land_cover": "unavailable"},
        "limitations": ["Mock forecast. Real P2 output required.", "ETI undetermined when inputs insufficient."],
        "source": "mock_pending_p2",
    }
