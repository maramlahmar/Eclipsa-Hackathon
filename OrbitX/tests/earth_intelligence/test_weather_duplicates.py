import pandas as pd

from earth_intelligence.prediction.weather import (
    validate_wind_grid,
    match_weather,
)


def make_row(source_row, wind_speed=20.0):
    return {
        "grid_id": "WIND-00",
        "latitude": 36.0,
        "longitude": 3.0,
        "timestamp_utc": "2026-11-27T10:00:00Z",
        "wind_speed_kmh": wind_speed,
        "wind_bearing_deg": 220.0,
        "terrain_slope_deg": 12.0,
        "fuel_dryness_index": 0.6,
        "source_file": "fixture.csv",
        "source_row_number": source_row,
        "is_valid": True,
    }


def test_conflicting_duplicates_are_all_rejected(tmp_path):
    path = tmp_path / "wind.csv"

    pd.DataFrame([
        make_row(10, 20.0),
        make_row(11, 25.0),
    ]).to_csv(path, index=False)

    accepted, report = validate_wind_grid(path)

    assert accepted.empty
    assert report["duplicate_audit"]["conflicting_duplicate_groups"] == 1
    assert report["duplicate_audit"]["conflicting_duplicate_rows_rejected"] == 2

    for rejection in report["rejection_details"]:
        assert "conflicting_duplicate_grid_timestamp" in rejection["reasons"]


def test_exact_duplicates_keep_one_record(tmp_path):
    path = tmp_path / "wind.csv"

    pd.DataFrame([
        make_row(10, 20.0),
        make_row(11, 20.0),
    ]).to_csv(path, index=False)

    accepted, report = validate_wind_grid(path)

    assert len(accepted) == 1
    assert report["duplicate_audit"]["exact_duplicate_groups"] == 1
    assert report["duplicate_audit"]["exact_duplicate_rows_rejected"] == 1


def test_weather_matching_reports_ambiguous_data(tmp_path):
    path = tmp_path / "wind.csv"

    pd.DataFrame([
        make_row(10, 20.0),
        make_row(11, 25.0),
    ]).to_csv(path, index=False)

    result = match_weather(
        path,
        36.0,
        3.0,
        "2026-11-27T10:00:00Z",
    )

    assert result["status"] == "ambiguous_data"

    candidate = result["ambiguous_candidates"][0]

    assert candidate["grid_id"] == "WIND-00"
    assert candidate["source_row_numbers"] == [10, 11]


def test_better_unambiguous_candidate_can_be_used(tmp_path):
    path = tmp_path / "wind.csv"

    rows = [
        make_row(10, 20.0),
        make_row(11, 25.0),
        {
            **make_row(12, 30.0),
            "grid_id": "WIND-01",
            "latitude": 36.05,
            "longitude": 3.0,
        },
    ]

    pd.DataFrame(rows).to_csv(path, index=False)

    result = match_weather(
        path,
        36.05,
        3.0,
        "2026-11-27T10:00:00Z",
    )

    assert result["status"] == "matched"
    assert result["grid_id"] == "WIND-01"
    assert result["ambiguous_candidates_within_tolerance"] == 1
