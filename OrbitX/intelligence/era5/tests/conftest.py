"""Shared fixtures for ERA5 GRIB ingestion tests.

The fixtures build small synthetic xarray datasets instead of binary GRIB
files. This keeps the tests fast and independent from eccodes. The thin
GRIB-opening layer in :meth:`Era5GribLoader.load` is exercised by running the
CLI against a real archive file; everything below that layer is unit tested.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
import xarray as xr

from intelligence.era5.settings import Era5Config

LATITUDE = np.array([37.0, 36.75], dtype="float64")
LONGITUDE = np.array([2.0, 2.25], dtype="float64")


def make_datasets(
    times: pd.DatetimeIndex | None = None,
    *,
    t2m_kelvin: float = 300.0,
    u10_value: float = 3.0,
    v10_value: float = 4.0,
    precipitation_metres: tuple[float, ...] = (0.0005, 0.0, 0.002),
) -> tuple[xr.Dataset, xr.Dataset]:
    if times is None:
        times = pd.date_range("2025-08-01T00:00:00", periods=3, freq="h")
    shape = (len(times), len(LATITUDE), len(LONGITUDE))

    instant = xr.Dataset(
        {
            "t2m": (
                ("time", "latitude", "longitude"),
                np.full(shape, t2m_kelvin, dtype="float32"),
                {"units": "K"},
            ),
            "u10": (
                ("time", "latitude", "longitude"),
                np.full(shape, u10_value, dtype="float32"),
                {"units": "m s**-1"},
            ),
            "v10": (
                ("time", "latitude", "longitude"),
                np.full(shape, v10_value, dtype="float32"),
                {"units": "m s**-1"},
            ),
        },
        coords={
            "time": times.values,
            "latitude": LATITUDE,
            "longitude": LONGITUDE,
        },
    )

    values = np.zeros((len(times), 1, len(LATITUDE), len(LONGITUDE)), dtype="float32")
    for index, amount in enumerate(precipitation_metres[: len(times)]):
        values[index, 0, :, :] = amount
    precipitation = xr.Dataset(
        {
            "tp": (
                ("time", "step", "latitude", "longitude"),
                values,
                {"units": "m"},
            )
        },
        coords={
            "time": times.values,
            "step": np.array([np.timedelta64(1, "h")]),
            "valid_time": (
                ("time", "step"),
                times.values[:, None],
            ),
            "latitude": LATITUDE,
            "longitude": LONGITUDE,
        },
    )
    return instant, precipitation


@pytest.fixture
def config(tmp_path: Path) -> Era5Config:
    return Era5Config(data_root=tmp_path)


@pytest.fixture
def datasets() -> tuple[xr.Dataset, xr.Dataset]:
    return make_datasets()


class FakeLoader:
    """Loader double for service tests."""

    def __init__(self, loaded: object) -> None:
        self.loaded = loaded
        self.calls: list[dict[str, object]] = []

    def load(self, path: Path, *, limit: int | None = None, period: str | None = None):
        self.calls.append({"path": path, "limit": limit, "period": period})
        return self.loaded


@pytest.fixture
def fake_loader(monkeypatch: pytest.MonkeyPatch) -> type[FakeLoader]:
    return FakeLoader


@pytest.fixture
def raw_file(tmp_path: Path) -> Path:
    folder = tmp_path / "01_RAW_DATA" / "04_WEATHER" / "ERA5" / "2025-08"
    folder.mkdir(parents=True)
    path = folder / "era5_test_2025-08.grib"
    path.write_bytes(b"GRIB-test-fixture")
    return path
