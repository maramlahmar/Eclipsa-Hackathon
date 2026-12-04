"""Tests for deterministic ERA5 storage and provenance metadata."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from intelligence.era5.exceptions import MultipleRawFilesError, RawFileNotFoundError
from intelligence.era5.loader import Era5GribLoader
from intelligence.era5.settings import Era5Config
from intelligence.era5.storage import Era5Store, sha256_file


def _loaded(config: Era5Config, datasets):
    return Era5GribLoader(config).normalize_datasets(*datasets)


def test_save_writes_gzip_csv_and_metadata(
    config: Era5Config, datasets, raw_file: Path
) -> None:
    loaded = _loaded(config, datasets)
    store = Era5Store(config=config)
    raw = store.raw_reference("2025-08", raw_file)

    metadata = store.save_normalized(
        "2025-08", loaded.frame, raw, loaded.stats
    )

    normalized = store.normalized_path("2025-08")
    metadata_path = store.metadata_path("2025-08")
    assert normalized.is_file()
    assert metadata_path.is_file()
    assert metadata.processed_file is not None
    assert metadata.processed_file.sha256 == sha256_file(normalized)
    assert metadata.processed_file.size_bytes == normalized.stat().st_size
    assert metadata.raw_file.sha256 == sha256_file(raw_file)

    payload = json.loads(metadata_path.read_text(encoding="utf-8"))
    assert payload["source"] == "ERA5"
    assert payload["dataset"] == "hourly_weather_grid"
    assert payload["period"] == "2025-08"
    assert payload["is_forecast"] is False
    assert payload["stats"]["rows_written"] == 12
    assert payload["stats"]["grid"]["nx"] == 2

    frame = pd.read_csv(normalized)
    assert list(frame.columns) == [
        "timestamp_utc",
        "latitude",
        "longitude",
        "temperature_c",
        "wind_u_ms",
        "wind_v_ms",
        "wind_speed_ms",
        "wind_direction_degrees",
        "precipitation_mm",
    ]
    assert frame["timestamp_utc"].iloc[0] == "2025-08-01T00:00:00Z"
    assert frame["temperature_c"].round(2).eq(26.85).all()
    assert frame["precipitation_mm"].tolist() == pytest.approx(
        [0.5, 0.5, 0.5, 0.5, 0.0, 0.0, 0.0, 0.0, 2.0, 2.0, 2.0, 2.0]
    )


def test_repeated_save_is_byte_identical(
    config: Era5Config, datasets, raw_file: Path
) -> None:
    loaded = _loaded(config, datasets)
    store = Era5Store(config=config)
    raw = store.raw_reference("2025-08", raw_file)

    first = store.save_normalized("2025-08", loaded.frame, raw, loaded.stats)
    second = store.save_normalized("2025-08", loaded.frame, raw, loaded.stats)
    assert first.processed_file is not None
    assert second.processed_file is not None
    assert first.processed_file.sha256 == second.processed_file.sha256


def test_is_current_detects_raw_and_partial_changes(
    config: Era5Config, datasets, raw_file: Path
) -> None:
    loaded = _loaded(config, datasets)
    store = Era5Store(config=config)
    raw = store.raw_reference("2025-08", raw_file)
    store.save_normalized("2025-08", loaded.frame, raw, loaded.stats)

    assert store.is_current("2025-08", raw) is True

    raw_file.write_bytes(b"changed GRIB bytes")
    changed = store.raw_reference("2025-08", raw_file)
    assert store.is_current("2025-08", changed) is False

    partial_stats = loaded.stats.model_copy(update={"is_partial": True})
    store.save_normalized("2025-08", loaded.frame, changed, partial_stats)
    assert store.is_current("2025-08", changed) is False


def test_metadata_round_trips(config: Era5Config, datasets, raw_file: Path) -> None:
    loaded = _loaded(config, datasets)
    store = Era5Store(config=config)
    raw = store.raw_reference("2025-08", raw_file)
    store.save_normalized("2025-08", loaded.frame, raw, loaded.stats)

    reloaded = store.load_metadata("2025-08")
    assert reloaded is not None
    assert reloaded.period == "2025-08"
    assert reloaded.stats.rows_written == 12
    assert reloaded.stats.grid.point_count == 4


def test_missing_raw_file_raises(config: Era5Config) -> None:
    store = Era5Store(config=config)
    with pytest.raises(RawFileNotFoundError):
        store.resolve_raw_file()


def test_multiple_raw_files_raise(config: Era5Config) -> None:
    folder = config.raw_root / "2025-08"
    folder.mkdir(parents=True)
    (folder / "a.grib").write_bytes(b"a")
    (folder / "b.grib").write_bytes(b"b")
    store = Era5Store(config=config)
    with pytest.raises(MultipleRawFilesError):
        store.resolve_raw_file()
