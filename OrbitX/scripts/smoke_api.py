"""Quick smoke test for VIGIFEU DZ backend APIs (P1-P6 + data).

The P1 run deliberately uses the canonical Increment 3 configuration
(limit=1500, eps=5 km, min_samples=3, 24 h window) so that running this smoke
also regenerates the gitignored P01/P2 artifacts from processed data instead of
overwriting them with a different sampling limit.
"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient
from backend.api.main import app

P1_LIMIT = 1500


def main():
    c = TestClient(app)
    checks = [
        ("GET", "/health", None),
        ("GET", "/api/data/status", None),
        ("GET", "/api/data/firms?limit=1", None),
        ("GET", "/api/data/geofences", None),
        ("GET", "/api/data/depots", None),
        ("GET", "/api/p1/candidates", None),
        ("GET", "/api/p1/priorities?limit=1", None),
        ("POST", f"/api/p1/run?limit={P1_LIMIT}&eps_km=5&min_samples=3&window_hours=24", {}),
        ("GET", "/api/p1/incidents?limit=1", None),
        ("POST", "/api/p2/forecast-from-p1?limit=5", {}),
        ("GET", "/api/p2/forecasts/latest", None),
        ("GET", "/api/p2/forecast/INC-SMOKE?lat=36.75&lon=3.06", None),
        ("POST", "/api/p3/evaluate?limit=3", {}),
        ("GET", "/api/p3/alerts?limit=1", None),
        ("POST", "/api/p4/evaluate", {"incident_id": "INC1", "target_latitude": 36.75, "target_longitude": 4.5, "inspection_duration_min": 10}),
        ("POST", "/api/p5/plan", {"incident_id": "INC1", "target_polygon": [[36.75, 3.05], [36.75, 3.06], [36.76, 3.06], [36.76, 3.05], [36.75, 3.05]], "sensor_swath_m": 450, "overlap": 0.2}),
        ("POST", "/api/p6/assess", {"previous": {"mission_id": "M1", "incident_id": "INC1", "phase": "IN_FLIGHT", "target_latitude": 36.75, "target_longitude": 4.5, "battery_pct": 80}, "current": {"mission_id": "M1", "incident_id": "INC1", "phase": "IN_FLIGHT", "target_latitude": 36.76, "target_longitude": 4.5, "battery_pct": 79}}),
    ]
    for method, path, body in checks:
        r = c.post(path, json=body) if method == "POST" else c.get(path)
        print(method, path, r.status_code)
        if r.status_code >= 400:
            print(r.text[:200])
            raise SystemExit(1)

    # Confirm the persisted P01 contract and the observation membership endpoint.
    incidents = c.get("/api/p1/incidents?limit=10").json()
    assert incidents.get("status") == "ok", incidents
    assert incidents.get("count", 0) > 0, incidents
    first = incidents["items"][0]
    for incident in incidents["items"]:
        assert incident.get("bbox"), f"{incident.get('incident_id')} missing bbox"
        assert incident.get("estimated_area_km2") is not None
        assert int(incident["observations_available"]) == int(incident["observation_count"])
    observations = c.get(f"/api/p1/incidents/{first['incident_id']}/observations").json()
    assert observations.get("status") == "ok", observations
    assert observations["count"] == int(first["observation_count"]), observations
    assert len(observations["items"]) == observations["count"]
    print("P1 incidents:", incidents["count"], "| first:", first["incident_id"], "| observations:", observations["count"])

    # Confirm P2 persisted forecasts are real GeoJSON.
    latest = c.get("/api/p2/forecasts/latest").json()
    assert latest.get("status") == "ok", latest
    assert latest.get("count", 0) > 0, latest
    polygons = sum(1 for item in latest["items"] for f in item.get("forecasts", []) if f.get("geometry", {}).get("type") in {"Polygon", "MultiPolygon"})
    print("P2 batches:", latest["count"], "| GeoJSON forecast polygons:", polygons)
    print("OK")


if __name__ == "__main__":
    main()
