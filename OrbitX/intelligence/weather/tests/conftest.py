"""Shared fixtures and import setup for the weather tests."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


@pytest.fixture
def sample_payload() -> dict:
    """A small, realistic NASA POWER hourly point response."""

    return {
        "type": "Feature",
        "geometry": {
            "type": "Point",
            "coordinates": [3.029, 36.721, 415.58],
        },
        "properties": {
            "parameter": {
                "T2M": {
                    "2024010100": 8.86,
                    "2024010101": 8.57,
                    "2024010102": 8.78,
                },
                "RH2M": {
                    "2024010100": 81.22,
                    "2024010101": 82.11,
                    "2024010102": 81.76,
                },
                "WS10M": {
                    "2024010100": 3.22,
                    "2024010101": 3.18,
                    "2024010102": 3.04,
                },
                "WD10M": {
                    "2024010100": 203.8,
                    "2024010101": 207.1,
                    "2024010102": 213.6,
                },
                "PRECTOTCORR": {
                    "2024010100": 0.0,
                    "2024010101": 0.01,
                    "2024010102": 0.02,
                },
            }
        },
        "header": {
            "title": "NASA/POWER Source Native Resolution Hourly Data",
            "api": {
                "version": "v2.10.5",
                "name": "POWER Hourly API",
            },
            "sources": ["MERRA2", "POWER"],
            "fill_value": -999.0,
            "time_standard": "UTC",
            "start": "20240101",
            "end": "20240101",
        },
        "messages": [],
        "parameters": {
            "T2M": {
                "units": "C",
                "longname": "Temperature at 2 Meters",
            },
            "RH2M": {
                "units": "%",
                "longname": "Relative Humidity at 2 Meters",
            },
            "WS10M": {
                "units": "m/s",
                "longname": "Wind Speed at 10 Meters",
            },
            "WD10M": {
                "units": "Degrees",
                "longname": "Wind Direction at 10 Meters",
            },
            "PRECTOTCORR": {
                "units": "mm/hour",
                "longname": "Precipitation Corrected",
            },
        },
        "times": {"data": 0.617, "process": 0.02},
    }
