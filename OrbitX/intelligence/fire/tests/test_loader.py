"""Tests for FIRMS CSV validation and normalisation."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from intelligence.fire.exceptions import (
    EmptyRawFileError,
    MissingColumnsError,
    UnknownProductError,
)
from intelligence.fire.loader import FirmsCsvLoader
from intelligence.fire.settings import NORMALIZED_COLUMNS, FirmsConfig


def test_modis_loader_validates_and_deduplicates(modis_root: Path, config: FirmsConfig) -> None:
    raw = modis_root / "01_RAW_DATA" / "01_NASA_FIRMS" / "MODIS" / (
        "fire_archive_M-C61_test.csv"
    )
    loaded = FirmsCsvLoader(config).load("MODIS", raw)

    assert loaded.stats.rows_read == 7
    assert loaded.stats.rows_rejected == 2
    assert loaded.stats.duplicates_removed == 1
    assert loaded.stats.rows_written == 4
    assert loaded.stats.rejected_reasons == {
        "invalid_or_missing_coordinates": 1,
        "invalid_or_missing_acquisition_time": 1,
    }

    frame = loaded.frame
    assert list(frame.columns) == list(NORMALIZED_COLUMNS)
    assert frame["detection_id"].is_unique
    assert frame["acq_datetime_utc"].tolist() == sorted(
        frame["acq_datetime_utc"].tolist()
    )

    confidence = dict(zip(frame["confidence_raw"], frame["confidence_class"]))
    assert confidence["26"] == "low"
    assert confidence["55"] == "nominal"
    assert confidence["95"] == "high"

    missing_frp = frame.loc[frame["confidence_raw"] == "12", "frp_mw"]
    assert missing_frp.isna().all()


def test_viirs_confidence_mapping(viirs_root: Path, config: FirmsConfig) -> None:
    raw = (
        viirs_root
        / "01_RAW_DATA"
        / "01_NASA_FIRMS"
        / "VIIRS_NOAA20"
        / "fire_archive_J1V-C2_test.csv"
    )
    loaded = FirmsCsvLoader(config).load("VIIRS_NOAA20", raw)
    frame = loaded.frame

    scores = frame.set_index("confidence_raw")["confidence_score"].to_dict()
    classes = frame.set_index("confidence_raw")["confidence_class"].to_dict()
    assert scores["l"] == 30.0
    assert scores["h"] == 90.0
    assert classes["l"] == "low"
    assert classes["h"] == "high"
    assert loaded.stats.unexpected_confidence_values == 0


def test_unknown_product_is_rejected(modis_root: Path, config: FirmsConfig) -> None:
    raw = modis_root / "01_RAW_DATA" / "01_NASA_FIRMS" / "MODIS" / (
        "fire_archive_M-C61_test.csv"
    )
    with pytest.raises(UnknownProductError):
        FirmsCsvLoader(config).load("NOPE", raw)


def test_missing_column_is_rejected(tmp_path: Path, config: FirmsConfig) -> None:
    raw = tmp_path / "broken.csv"
    raw.write_text("latitude,longitude\n1,2\n", encoding="utf-8")
    with pytest.raises(MissingColumnsError):
        FirmsCsvLoader(config).load("MODIS", raw)


def test_empty_file_is_rejected(tmp_path: Path, config: FirmsConfig) -> None:
    raw = tmp_path / "empty.csv"
    raw.write_text("", encoding="utf-8")
    with pytest.raises(EmptyRawFileError):
        FirmsCsvLoader(config).load("MODIS", raw)


def test_numeric_fields_never_become_zero(modis_root: Path, config: FirmsConfig) -> None:
    raw = modis_root / "01_RAW_DATA" / "01_NASA_FIRMS" / "MODIS" / (
        "fire_archive_M-C61_test.csv"
    )
    frame = FirmsCsvLoader(config).load("MODIS", raw).frame
    assert pd.api.types.is_float_dtype(frame["frp_mw"])
    assert frame["frp_mw"].isna().sum() == 1
    assert not (frame["frp_mw"].fillna(1.0) == 0.0).any()
