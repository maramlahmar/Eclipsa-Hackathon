import pandas as pd
import pytest

from earth_intelligence.prediction.weather import (
    WeatherMatchConfig,
    match_weather,
    validate_wind_grid,
)


def _csv(
    path,
    lat=36.0,
    lon=3.0,
    timestamp="2026-11-27T10:00:00Z",
):
    pd.DataFrame([{
        "grid_id": "W1",
        "latitude": lat,
        "longitude": lon,
        "timestamp_utc": timestamp,
        "wind_speed_kmh": 20.0,
        "wind_bearing_deg": 220.0,
        "terrain_slope_deg": 12.0,
        "fuel_dryness_index": 0.6,
        "source_file": "fixture.csv",
        "is_valid": True,
    }]).to_csv(path, index=False)


# --------------------------------------------------
# EXISTING WEATHER MATCHING TESTS
# --------------------------------------------------

def test_weather_match_within_tolerance(tmp_path):
    path = tmp_path / "wind.csv"
    _csv(path)

    result = match_weather(
        path, 36.0, 3.0, "2026-11-27T10:00:00Z"
    )

    assert result["status"] == "matched"
    assert result["wind_speed_kmh"] == 20.0


def test_weather_out_of_coverage(tmp_path):
    path = tmp_path / "wind.csv"
    _csv(path, lat=31.0, lon=-1.0)

    result = match_weather(
        path, 36.0, 3.0, "2026-11-27T10:00:00Z"
    )

    assert result["status"] == "out_of_coverage"


def test_weather_time_unavailable(tmp_path):
    path = tmp_path / "wind.csv"
    _csv(path, timestamp="2026-11-27T10:00:00Z")

    result = match_weather(
        path, 36.0, 3.0, "2026-11-27T15:00:00Z"
    )

    assert result["status"] == "time_unavailable"


# --------------------------------------------------
# UPDATED BOUNDARY TESTS
# --------------------------------------------------

def test_incident_outside_grid_bbox_can_match_nearby_node(tmp_path):
    path = tmp_path / "wind.csv"
    _csv(path, lat=36.0, lon=3.0)

    result = match_weather(
        path, 36.7, 3.0, "2026-11-27T10:00:00Z"
    )

    assert result["status"] == "matched"
    assert result["inside_grid_bbox"] is False
    assert result["distance_km"] < 120.0


def test_incident_beyond_max_distance_is_not_matched(tmp_path):
    path = tmp_path / "wind.csv"
    _csv(path, lat=36.0, lon=3.0)

    result = match_weather(
        path, 38.0, 3.0, "2026-11-27T10:00:00Z"
    )

    assert result["status"] == "out_of_coverage"


# --------------------------------------------------
# VALIDATION TESTS
# --------------------------------------------------

def test_non_finite_wind_speed_is_rejected(tmp_path):
    path = tmp_path / "wind.csv"
    _csv(path)

    frame = pd.read_csv(path)
    frame.loc[0, "wind_speed_kmh"] = float("inf")
    frame.to_csv(path, index=False)

    accepted, report = validate_wind_grid(path)

    assert accepted.empty
    assert report["rejected_rows"] == 1

    reasons = report["rejection_details"][0]["reasons"]

    assert "non_finite:wind_speed_kmh" in reasons


def test_fuel_dryness_outside_zero_one_is_rejected(tmp_path):
    path = tmp_path / "wind.csv"
    _csv(path)

    frame = pd.read_csv(path)
    frame.loc[0, "fuel_dryness_index"] = 1.2
    frame.to_csv(path, index=False)

    accepted, report = validate_wind_grid(path)

    assert accepted.empty
    assert report["rejected_rows"] == 1

    reasons = report["rejection_details"][0]["reasons"]

    assert "out_of_range:fuel_dryness_index" in reasons


def test_bearing_360_is_rejected(tmp_path):
    path = tmp_path / "wind.csv"
    _csv(path)

    frame = pd.read_csv(path)
    frame.loc[0, "wind_bearing_deg"] = 360
    frame.to_csv(path, index=False)

    accepted, report = validate_wind_grid(path)

    assert accepted.empty
    assert report["rejected_rows"] == 1

    reasons = report["rejection_details"][0]["reasons"]

    assert "out_of_range:wind_bearing_deg" in reasons


def test_invalid_source_flag_is_rejected(tmp_path):
    path = tmp_path / "wind.csv"
    _csv(path)

    frame = pd.read_csv(path)
    frame.loc[0, "is_valid"] = False
    frame.to_csv(path, index=False)

    accepted, report = validate_wind_grid(path)

    assert accepted.empty
    assert report["rejected_rows"] == 1

    reasons = report["rejection_details"][0]["reasons"]

    assert "source_is_valid_false_or_unrecognized" in reasons


def test_past_only_policy_rejects_future_weather(tmp_path):
    path = tmp_path / "wind.csv"

    _csv(
        path,
        timestamp="2026-11-27T10:30:00Z",
    )

    config = WeatherMatchConfig(
        max_distance_km=120.0,
        max_time_delta_hours=1.0,
        time_policy="past_only",
    )

    result = match_weather(
        path,
        36.0,
        3.0,
        "2026-11-27T10:00:00Z",
        config,
    )

    assert result["status"] == "time_unavailable"


def test_non_finite_matching_tolerance_is_rejected(tmp_path):
    path = tmp_path / "wind.csv"
    _csv(path)

    config = WeatherMatchConfig(
        max_distance_km=float("nan")
    )

    with pytest.raises(ValueError):
        match_weather(
            path,
            36.0,
            3.0,
            "2026-11-27T10:00:00Z",
            config,
        )


def test_rejection_ledger_preserves_source_row_number(tmp_path):
    path = tmp_path / "wind.csv"
    _csv(path)

    frame = pd.read_csv(path)

    invalid_row = frame.iloc[0].copy()
    invalid_row["grid_id"] = "WIND-01"
    invalid_row["latitude"] = 91.0

    frame = pd.concat(
        [frame, pd.DataFrame([invalid_row])],
        ignore_index=True,
    )

    frame.to_csv(path, index=False)

    accepted, report = validate_wind_grid(path)

    assert len(accepted) == 1
    assert report["rejected_rows"] == 1

    rejection = report["rejection_details"][0]

    assert rejection["source_row_number"] == 3
    assert "out_of_range:latitude" in rejection["reasons"]


def test_weather_match_includes_validation_metadata(tmp_path):
    path = tmp_path / "wind.csv"
    _csv(path)

    result = match_weather(
        path,
        36.0,
        3.0,
        "2026-11-27T10:00:00Z",
    )

    assert result["status"] == "matched"
    assert result["grid_validation"]["total_rows"] == 1
    assert result["grid_validation"]["accepted_rows"] == 1
    assert result["grid_validation"]["rejected_rows"] == 0
    assert result["spatial_node_count"] == 1
    assert result["inside_grid_bbox"] is True
