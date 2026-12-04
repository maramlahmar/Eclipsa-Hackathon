"""Tests for ERA5 ingestion orchestration and freshness handling."""

from __future__ import annotations

from pathlib import Path

import pytest

from intelligence.era5.exceptions import RawFileNotFoundError
from intelligence.era5.loader import Era5GribLoader
from intelligence.era5.service import Era5IngestionService
from intelligence.era5.settings import Era5Config
from intelligence.era5.storage import Era5Store

from .conftest import FakeLoader


def _service(config: Era5Config, datasets) -> Era5IngestionService:
    loaded = Era5GribLoader(config).normalize_datasets(*datasets)
    return Era5IngestionService(
        config=config,
        loader=FakeLoader(loaded),  # type: ignore[arg-type]
        store=Era5Store(config=config),
    )


def test_ingest_writes_then_skips_current_output(
    config: Era5Config, datasets, raw_file: Path
) -> None:
    service = _service(config, datasets)

    first = service.ingest(raw_path=raw_file)
    assert first.skipped is False
    assert first.period == "2025-08"
    assert first.timesteps == 3
    assert first.rows_written == 12
    assert first.processed_path is not None
    assert (config.data_root / first.processed_path).is_file()

    second = service.ingest(raw_path=raw_file)
    assert second.skipped is True
    assert second.rows_written == 12


def test_force_recomputes_current_output(
    config: Era5Config, datasets, raw_file: Path
) -> None:
    service = _service(config, datasets)
    service.ingest(raw_path=raw_file)

    forced = service.ingest(raw_path=raw_file, force=True)
    assert forced.skipped is False
    assert forced.rows_written == 12


def test_ingest_all_requires_raw_files(config: Era5Config, datasets) -> None:
    service = _service(config, datasets)
    with pytest.raises(RawFileNotFoundError):
        service.ingest_all()


def test_ingest_all_processes_discovered_files(
    config: Era5Config, datasets, raw_file: Path
) -> None:
    service = _service(config, datasets)
    results = service.ingest_all()
    assert len(results) == 1
    assert results[0].period == "2025-08"
    assert results[0].skipped is False
