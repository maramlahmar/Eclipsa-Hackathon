"""Tests for FIRMS processed storage and service orchestration."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from intelligence.fire.exceptions import (
    MultipleRawFilesError,
    RawFileNotFoundError,
)
from intelligence.fire.service import FirmsIngestionService
from intelligence.fire.settings import FirmsConfig
from intelligence.fire.storage import FirmsStore, sha256_file


def test_ingest_writes_normalized_output_and_metadata(
    modis_root: Path, config: FirmsConfig
) -> None:
    service = FirmsIngestionService(config=config)
    result = service.ingest_product("MODIS")

    assert result.skipped is False
    assert result.rows_written == 4
    assert result.processed_path is not None
    assert result.metadata_path is not None

    store = FirmsStore(config=config)
    normalized = store.data_root / result.processed_path
    metadata_path = store.data_root / result.metadata_path
    assert normalized.is_file()
    assert metadata_path.is_file()

    payload = json.loads(metadata_path.read_text(encoding="utf-8"))
    assert payload["source"] == "NASA_FIRMS"
    assert payload["product"] == "MODIS"
    assert payload["is_operational"] is False
    assert payload["requires_human_review"] is True
    assert payload["stats"]["rows_written"] == 4
    assert payload["raw_file"]["sha256"] == sha256_file(
        store.data_root / payload["raw_file"]["path"]
    )

    frame = pd.read_csv(normalized)
    assert len(frame) == 4
    assert frame["detection_id"].is_unique
    assert frame["confidence_class"].isin(
        ["low", "nominal", "high", "unknown"]
    ).all()
    assert frame["frp_mw"].isna().sum() == 1


def test_second_run_skips_unchanged_input(
    modis_root: Path, config: FirmsConfig
) -> None:
    service = FirmsIngestionService(config=config)
    first = service.ingest_product("MODIS")
    second = service.ingest_product("MODIS")

    assert first.skipped is False
    assert second.skipped is True
    assert second.processed_path == first.processed_path
    assert second.rows_written == first.rows_written


def test_force_recomputes_identical_processed_file(
    modis_root: Path, config: FirmsConfig
) -> None:
    service = FirmsIngestionService(config=config)
    first = service.ingest_product("MODIS")
    store = FirmsStore(config=config)
    first_hash = sha256_file(store.data_root / first.processed_path)

    forced = service.ingest_product("MODIS", force=True)
    second_hash = sha256_file(store.data_root / forced.processed_path)

    assert forced.skipped is False
    assert first_hash == second_hash


def test_ingest_all_discovers_products(
    modis_root: Path, viirs_root: Path, config: FirmsConfig
) -> None:
    service = FirmsIngestionService(config=config)
    available = service.available_raw_files()
    assert set(available) == {"MODIS", "VIIRS_NOAA20"}

    results = service.ingest_all()
    assert {result.product.value for result in results} == {
        "MODIS",
        "VIIRS_NOAA20",
    }


def test_missing_raw_file_raises(tmp_path: Path) -> None:
    config = FirmsConfig(data_root=tmp_path)
    service = FirmsIngestionService(config=config)
    with pytest.raises(RawFileNotFoundError):
        service.ingest_product("MODIS")


def test_multiple_raw_files_raise(tmp_path: Path) -> None:
    folder = tmp_path / "01_RAW_DATA" / "01_NASA_FIRMS" / "MODIS"
    folder.mkdir(parents=True)
    (folder / "a.csv").write_text("x", encoding="utf-8")
    (folder / "b.csv").write_text("x", encoding="utf-8")
    config = FirmsConfig(data_root=tmp_path)
    service = FirmsIngestionService(config=config)
    with pytest.raises(MultipleRawFilesError):
        service.ingest_product("MODIS")
