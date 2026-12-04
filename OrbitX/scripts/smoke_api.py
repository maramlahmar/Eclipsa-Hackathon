"""Quick smoke test for VIGIFEU DZ backend APIs (P1-P6 + data)."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient
from backend.api.main import app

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
        ("POST", "/api/p1/run?limit=200&eps_km=5&min_samples=3&window_hours=24", {}),
        ("GET", "/api/p1/incidents?limit=1", None),
        ("GET", "/api/p2/forecast/INC-SMOKE?lat=36.75&lon=3.06", None),
        ("POST", "/api/p3/evaluate?limit=3", {}),
        ("GET", "/api/p3/alerts?limit=1", None),
        ("POST", "/api/p4/evaluate", {"incident_id":"INC1","target_latitude":36.75,"target_longitude":4.5,"inspection_duration_min":10}),
        ("POST", "/api/p5/plan", {"incident_id":"INC1","target_polygon":[[36.75,3.05],[36.75,3.06],[36.76,3.06],[36.76,3.05],[36.75,3.05]],"sensor_swath_m":450,"overlap":0.2}),
        ("POST", "/api/p6/assess", {"previous":{"mission_id":"M1","incident_id":"INC1","phase":"IN_FLIGHT","target_latitude":36.75,"target_longitude":4.5,"battery_pct":80},"current":{"mission_id":"M1","incident_id":"INC1","phase":"IN_FLIGHT","target_latitude":36.76,"target_longitude":4.5,"battery_pct":79}}),
    ]
    for method, path, body in checks:
        r = c.post(path, json=body) if method == "POST" else c.get(path)
        print(method, path, r.status_code)
        if r.status_code >= 400:
            print(r.text[:200])
            raise SystemExit(1)
    print("OK")

if __name__ == "__main__":
    main()
