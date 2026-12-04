import pandas as pd

from earth_intelligence.prediction.weather import match_weather


def test_outside_bbox_detection_can_match_nearby_node(tmp_path):

    path = tmp_path / "wind.csv"

    rows = [{
        "grid_id": "WIND-00",
        "latitude": 36.0,
        "longitude": 3.0,
        "timestamp_utc": "2026-11-27T10:00:00Z",
        "wind_speed_kmh": 20.0,
        "wind_bearing_deg": 220.0,
        "terrain_slope_deg": 12.0,
        "fuel_dryness_index": 0.6,
        "source_file": "fixture.csv",
        "source_row_number": 10,
        "is_valid": True,
    }]

    pd.DataFrame(rows).to_csv(path, index=False)

    result = match_weather(
        path,
        36.0,
        4.0,
        "2026-11-27T10:00:00Z",
    )

    assert result["status"] == "matched"
    assert result["grid_id"] == "WIND-00"
    assert result["inside_grid_bbox"] is False
    assert result["distance_km"] < 120.0
    assert "Outside rectangular bounds" in result["coverage_note"]
