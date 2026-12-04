"""Tests for ERA5 grid validation and field normalisation."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from intelligence.era5.exceptions import (
    InvalidGribError,
    InvalidGridError,
    InvalidTimeAxisError,
    MissingVariablesError,
    MultiplePeriodsError,
    PeriodMismatchError,
)
from intelligence.era5.loader import Era5GribLoader
from intelligence.era5.settings import NORMALIZED_COLUMNS, Era5Config

from .conftest import LONGITUDE, LATITUDE, make_datasets


def test_normalises_all_fields(config: Era5Config, datasets) -> None:
    instant, precipitation = datasets
    loaded = Era5GribLoader(config).normalize_datasets(instant, precipitation)

    assert loaded.period == "2025-08"
    assert loaded.variables == ["t2m", "u10", "v10", "tp"]
    assert len(loaded.frame) == 3 * 4
    assert list(loaded.frame.columns) == list(NORMALIZED_COLUMNS)

    frame = loaded.frame
    assert frame["timestamp_utc"].is_monotonic_increasing
    assert frame["latitude"].tolist() == [36.75, 36.75, 37.0, 37.0] * 3
    assert frame["longitude"].tolist() == [2.0, 2.25, 2.0, 2.25] * 3
    assert frame["temperature_c"].round(2).eq(26.85).all()
    assert frame["wind_speed_ms"].round(6).eq(5.0).all()

    expected_direction = (270.0 - np.degrees(np.arctan2(4.0, 3.0))) % 360.0
    assert np.allclose(
        frame["wind_direction_degrees"], expected_direction, atol=1e-3
    )
    assert frame["precipitation_mm"].tolist() == pytest.approx(
        [0.5, 0.5, 0.5, 0.5, 0.0, 0.0, 0.0, 0.0, 2.0, 2.0, 2.0, 2.0]
    )

    assert loaded.stats.timesteps == 3
    assert loaded.stats.grid_points == 4
    assert loaded.stats.rows_written == 12
    assert loaded.stats.is_partial is False
    assert loaded.stats.missing_values["temperature_c"] == 0
    assert loaded.stats.negative_precipitation_values == 0
    assert loaded.grid.nx == 2
    assert loaded.grid.ny == 2
    assert loaded.grid.resolution_degrees == 0.25


def test_limit_marks_output_partial(config: Era5Config, datasets) -> None:
    instant, precipitation = datasets
    loaded = Era5GribLoader(config).normalize_datasets(
        instant, precipitation, limit=1
    )
    assert loaded.stats.is_partial is True
    assert loaded.stats.timesteps == 1
    assert loaded.stats.rows_written == 4
    assert loaded.frame["timestamp_utc"].nunique() == 1
    assert loaded.stats.temporal_range.start_utc == loaded.stats.temporal_range.end_utc


def test_sentinel_values_become_null(config: Era5Config, datasets) -> None:
    instant, precipitation = datasets
    instant["t2m"].values[0, 0, 0] = 3.4e38
    loaded = Era5GribLoader(config).normalize_datasets(instant, precipitation)
    assert loaded.stats.missing_values["temperature_c"] == 1
    assert loaded.frame["temperature_c"].isna().sum() == 1


def test_zero_wind_speed_has_null_direction(config: Era5Config, datasets) -> None:
    instant, precipitation = datasets
    # The loader orients latitude ascending, so the southern cell (row 1 in the
    # descending fixture) is the first row of the output.
    instant["u10"].values[0, 1, 0] = 0.0
    instant["v10"].values[0, 1, 0] = 0.0
    loaded = Era5GribLoader(config).normalize_datasets(instant, precipitation)
    assert loaded.frame["wind_speed_ms"].iloc[0] == 0.0
    assert pd.isna(loaded.frame["wind_direction_degrees"].iloc[0])


def test_precipitation_millimetre_unit_is_not_rescaled(
    config: Era5Config, datasets
) -> None:
    instant, precipitation = datasets
    millimetres = precipitation["tp"].values * 1000.0
    precipitation = precipitation.assign(
        tp=(
            ("time", "step", "latitude", "longitude"),
            millimetres,
            {"units": "mm"},
        )
    )
    loaded = Era5GribLoader(config).normalize_datasets(instant, precipitation)
    assert loaded.frame["precipitation_mm"].max() == 2.0


def test_non_hourly_time_axis_is_rejected(config: Era5Config) -> None:
    times = pd.DatetimeIndex(["2025-08-01T00:00:00", "2025-08-01T02:00:00"])
    instant, precipitation = make_datasets(times)
    with pytest.raises(InvalidTimeAxisError):
        Era5GribLoader(config).normalize_datasets(instant, precipitation)


def test_irregular_grid_is_rejected(config: Era5Config, datasets) -> None:
    instant, precipitation = datasets
    instant = instant.assign_coords(latitude=np.array([37.0, 36.7]))
    with pytest.raises(InvalidGridError):
        Era5GribLoader(config).normalize_datasets(instant, precipitation)


def test_missing_variable_is_rejected(config: Era5Config, datasets) -> None:
    instant, precipitation = datasets
    with pytest.raises(MissingVariablesError):
        Era5GribLoader(config).normalize_datasets(
            instant.drop_vars("u10"), precipitation
        )


def test_period_mismatch_is_rejected(config: Era5Config, datasets) -> None:
    instant, precipitation = datasets
    with pytest.raises(PeriodMismatchError):
        Era5GribLoader(config).normalize_datasets(
            instant, precipitation, period="2025-07"
        )


def test_multiple_months_are_rejected(config: Era5Config) -> None:
    times = pd.DatetimeIndex(["2025-08-31T23:00:00", "2025-09-01T00:00:00"])
    instant, precipitation = make_datasets(times)
    with pytest.raises(MultiplePeriodsError):
        Era5GribLoader(config).normalize_datasets(instant, precipitation)


def test_unsupported_temperature_unit_is_rejected(
    config: Era5Config, datasets
) -> None:
    instant, precipitation = datasets
    instant["t2m"].attrs["units"] = "F"
    with pytest.raises(InvalidGribError):
        Era5GribLoader(config).normalize_datasets(instant, precipitation)


def test_grid_orientation_is_normalised(config: Era5Config, datasets) -> None:
    instant, precipitation = datasets
    # Descending latitude from the fixture already exercises the reorientation;
    # assert the output is ascending and the value at the north cell is kept.
    loaded = Era5GribLoader(config).normalize_datasets(instant, precipitation)
    assert loaded.grid.min_latitude == float(LATITUDE.min())
    assert loaded.grid.max_latitude == float(LATITUDE.max())
    assert loaded.grid.min_longitude == float(LONGITUDE.min())
    assert loaded.frame["latitude"].iloc[0] == float(LATITUDE.min())
