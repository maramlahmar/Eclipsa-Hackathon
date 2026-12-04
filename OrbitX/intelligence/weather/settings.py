"""Central configuration for the NASA POWER weather integration.

All API and storage configuration is kept here.  Values can be overridden
through environment variables so the same service can be reused by P01, P02,
P04 and P06 without changing source code.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

DEFAULT_BASE_URL = "https://power.larc.nasa.gov"
DEFAULT_HOURLY_PATH = "/api/temporal/hourly/point"
DEFAULT_COMMUNITY = "RE"
DEFAULT_TIMEOUT_SECONDS = 60.0
DEFAULT_CONNECT_TIMEOUT_SECONDS = 10.0
DEFAULT_RECENT_WINDOW_DAYS = 3

# The NASA POWER Hourly API documents availability from 2001-01-01 onward.
MIN_HOURLY_DATE = date(2001, 1, 1)

DEFAULT_PARAMETERS: tuple[str, ...] = (
    "T2M",
    "RH2M",
    "WS10M",
    "WD10M",
    "PRECTOTCORR",
)

PROCESSING_LATENCY_NOTE = (
    "NASA POWER meteorology (including MERRA-2 / GEOS-IT based parameters) "
    "typically has a 2-3 day processing delay. The most recent timestamps "
    "returned can therefore lag real time. The values are modelled/reanalysis "
    "estimates, not live local weather-station observations."
)

DATA_NATURE_NOTE = (
    "NASA POWER hourly values are modelled/reanalysis estimates at the source "
    "grid resolution. They are not direct measurements from a local weather "
    "station and may differ from conditions at the exact requested point."
)

FORECAST_LIMITATION_NOTE = (
    "NASA POWER is a historical/reanalysis data service. Future forecast data "
    "is NOT provided. These values must not be used as a substitute for a "
    "future wind or weather forecast."
)

ATTRIBUTION_NOTE = (
    "Source: NASA POWER (Prediction Of Worldwide Energy Resources), NASA "
    "Langley Research Center. See https://power.larc.nasa.gov/ for terms, "
    "documentation and attribution guidance."
)


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        value = float(raw)
    except ValueError:
        return default
    return value if value > 0 else default


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        value = int(raw)
    except ValueError:
        return default
    return value if value >= 0 else default


def _env_parameters() -> tuple[str, ...]:
    raw = os.getenv("NASA_POWER_PARAMETERS")
    if not raw:
        return DEFAULT_PARAMETERS
    values = tuple(item.strip() for item in raw.split(",") if item.strip())
    return values or DEFAULT_PARAMETERS


def default_data_root() -> Path:
    """Return the project data directory.

    ``NASA_POWER_DATA_ROOT`` can point the integration at another data root
    (useful for tests or deployments).  By default it resolves to
    ``<repository>/data``.
    """

    configured = os.getenv("NASA_POWER_DATA_ROOT")
    if configured:
        return Path(configured).expanduser().resolve()
    return (Path(__file__).resolve().parents[2] / "data").resolve()


@dataclass(frozen=True, slots=True)
class NasaPowerConfig:
    """Immutable configuration for retrieval, normalisation and storage."""

    base_url: str = DEFAULT_BASE_URL
    hourly_path: str = DEFAULT_HOURLY_PATH
    community: str = DEFAULT_COMMUNITY
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS
    connect_timeout_seconds: float = DEFAULT_CONNECT_TIMEOUT_SECONDS
    recent_window_days: int = DEFAULT_RECENT_WINDOW_DAYS
    parameters: tuple[str, ...] = DEFAULT_PARAMETERS
    data_root: Path = field(default_factory=default_data_root)

    @property
    def hourly_endpoint(self) -> str:
        return f"{self.base_url.rstrip('/')}/{self.hourly_path.lstrip('/')}"

    @classmethod
    def from_env(cls) -> "NasaPowerConfig":
        return cls(
            base_url=os.getenv("NASA_POWER_BASE_URL", DEFAULT_BASE_URL),
            hourly_path=os.getenv("NASA_POWER_HOURLY_PATH", DEFAULT_HOURLY_PATH),
            community=os.getenv("NASA_POWER_COMMUNITY", DEFAULT_COMMUNITY),
            timeout_seconds=_env_float(
                "NASA_POWER_TIMEOUT_SECONDS", DEFAULT_TIMEOUT_SECONDS
            ),
            connect_timeout_seconds=_env_float(
                "NASA_POWER_CONNECT_TIMEOUT_SECONDS",
                DEFAULT_CONNECT_TIMEOUT_SECONDS,
            ),
            recent_window_days=_env_int(
                "NASA_POWER_RECENT_WINDOW_DAYS", DEFAULT_RECENT_WINDOW_DAYS
            ),
            parameters=_env_parameters(),
            data_root=default_data_root(),
        )
