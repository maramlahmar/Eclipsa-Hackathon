"""Run a clearly labelled Member 2 P02/P03 demonstration from OrbitX root."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from earth_intelligence.prediction.weather import match_weather
from earth_intelligence.prediction.spread import generate_spread_forecasts
from earth_intelligence.risk.geofencing import intersect_forecasts_with_geofences
from earth_intelligence.risk.eti import estimate_eti
from adaptive_response.state_manager import StateManager
from adaptive_response.orchestrator import process_update


DATA = ROOT / "data" / "02_PROCESSED_DATA" / "ORGANIZER" / "TRACK2_EARTHWATCH"
OUTPUT = ROOT / "data" / "03_OUTPUTS" / "member2_demo"


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    incident = {
        "incident_id": "SIM-MEMBER2-001",
        "latitude": 36.14,
        "longitude": 1.605,
        "observed_at_utc": "2026-11-27T10:00:00Z",
        "frp_mean_mw": 18.0,
        "footprint_area_km2": 0.02,
        "severity": "MEDIUM",
        "is_simulated": True,
        "source": "member2_demo_fixture_not_P01_output",
    }

    weather = match_weather(
        DATA / "wind_terrain_grid_normalized.csv",
        incident["latitude"],
        incident["longitude"],
        incident["observed_at_utc"],
    )
    forecast = generate_spread_forecasts(incident, weather)
    geofence_result = intersect_forecasts_with_geofences(
        forecast, DATA / "geofences_normalized.geojson"
    ) if forecast.get("status") == "generated" else {
        "incident_id": incident["incident_id"], "intersections": [],
        "coverage_note": "Forecast unavailable; geofences were not evaluated."
    }
    eti = estimate_eti(geofence_result)

    state_manager = StateManager(OUTPUT / "p03_alert_history.sqlite")
    p03_result = process_update(
        incident, forecast, geofence_result, eti, state_manager
    )

    (OUTPUT / "weather_match.json").write_text(
        json.dumps(weather, indent=2), encoding="utf-8"
    )
    (OUTPUT / "p02_forecast.json").write_text(
        json.dumps(forecast, indent=2), encoding="utf-8"
    )
    (OUTPUT / "p02_geofence_intersections.json").write_text(
        json.dumps(geofence_result, indent=2), encoding="utf-8"
    )
    (OUTPUT / "p02_eti.json").write_text(
        json.dumps(eti, indent=2), encoding="utf-8"
    )
    (OUTPUT / "p03_result.json").write_text(
        json.dumps(p03_result, indent=2), encoding="utf-8"
    )

    print("Member 2 demonstration completed.")
    print(f"Weather status: {weather.get('status')}")
    print(f"Forecast status: {forecast.get('status')}")
    print(f"Geofence intersections: {len(geofence_result.get('intersections', []))}")
    print(f"ETI status: {eti.get('eti_status')}")
    print(f"Alerts created: {p03_result.get('alerts_created_count')}")
    print(f"Output folder: {OUTPUT}")


if __name__ == "__main__":
    main()
