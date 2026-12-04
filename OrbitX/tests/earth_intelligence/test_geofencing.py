import json
from shapely.geometry import mapping, box

from earth_intelligence.risk.geofencing import intersect_forecasts_with_geofences


def test_forecast_intersects_geofence(tmp_path):
    zone = {
        "type": "FeatureCollection",
        "features": [{
            "type": "Feature",
            "properties": {"zone_id": "Z1", "name": "Test Zone",
                           "category": "Forest", "priority": "HIGH",
                           "is_valid": True},
            "geometry": mapping(box(2.9, 35.9, 3.1, 36.1)),
        }],
    }
    path = tmp_path / "zones.geojson"
    path.write_text(json.dumps(zone), encoding="utf-8")
    forecast = {
        "incident_id": "I1",
        "forecasts": [{"horizon_hours": 1, "geometry": mapping(box(3.0, 36.0, 3.2, 36.2))}],
    }
    result = intersect_forecasts_with_geofences(forecast, path)
    assert len(result["intersections"]) == 1
    assert result["intersections"][0]["zone_id"] == "Z1"
