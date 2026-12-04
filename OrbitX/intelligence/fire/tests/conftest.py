"""Shared fixtures for NASA FIRMS ingestion tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from intelligence.fire.settings import FirmsConfig

HEADER = (
    "latitude,longitude,brightness,scan,track,acq_date,acq_time,satellite,"
    "instrument,confidence,version,bright_t31,frp,daynight,type"
)

MODIS_ROWS = [
    # valid, low confidence, exact duplicate appears again below
    "35.8095,-0.2503,300.3,2.7,1.6,2018-01-01,1132,Terra,MODIS,26,6.03,287.9,13.3,D,2",
    "35.8100,-0.2600,305.1,1.0,1.0,2018-01-01,1310,Aqua,MODIS,55,6.03,290.1,7.4,D,0",
    "36.2000,3.1000,330.0,1.0,1.0,2018-02-02,42,Aqua,MODIS,95,6.03,300.0,50.0,N,0",
    # missing optional numeric value
    "36.3000,3.2000,,1.0,1.0,2018-02-02,55,Terra,MODIS,12,6.03,295.0,,D,0",
    # invalid coordinates
    "999.0,3.3000,300.0,1.0,1.0,2018-02-02,100,Terra,MODIS,40,6.03,290.0,1.0,D,0",
    # invalid date
    "36.4000,3.4000,300.0,1.0,1.0,not-a-date,100,Terra,MODIS,40,6.03,290.0,1.0,D,0",
    # exact duplicate of the first row
    "35.8095,-0.2503,300.3,2.7,1.6,2018-01-01,1132,Terra,MODIS,26,6.03,287.9,13.3,D,2",
]

VIIRS_ROWS = [
    "36.79472,7.6995,296.12,0.45,0.39,2018-04-01,134,N20,VIIRS,l,2,280.87,0.35,N,2",
    "36.76162,7.30967,299.2,0.49,0.4,2018-04-01,103,N21,VIIRS,h,2,275.64,0.94,N,2",
    "36.76162,7.30967,299.2,0.49,0.4,2018-04-01,103,N21,VIIRS,n,2,275.64,0.94,N,2",
]


def write_raw(data_root: Path, product: str, rows: list[str], name: str) -> Path:
    folder = data_root / "01_RAW_DATA" / "01_NASA_FIRMS" / product
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_text("\n".join([HEADER, *rows]) + "\n", encoding="utf-8")
    return path


@pytest.fixture
def modis_root(tmp_path: Path) -> Path:
    write_raw(tmp_path, "MODIS", MODIS_ROWS, "fire_archive_M-C61_test.csv")
    return tmp_path


@pytest.fixture
def viirs_root(tmp_path: Path) -> Path:
    write_raw(
        tmp_path,
        "VIIRS_NOAA20",
        VIIRS_ROWS,
        "fire_archive_J1V-C2_test.csv",
    )
    return tmp_path


@pytest.fixture
def config(tmp_path: Path) -> FirmsConfig:
    return FirmsConfig(data_root=tmp_path)
