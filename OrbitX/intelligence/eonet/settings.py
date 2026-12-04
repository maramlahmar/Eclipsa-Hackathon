"""Central configuration for the NASA EONET v3 integration.

No API key is required for the public EONET API.  Configuration is deliberately
centralised here so the connector can be reused by P01, P03 and later
schedulers without changing source code.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_BASE_URL = "https://eonet.gsfc.nasa.gov/api/v3"
DEFAULT_EVENTS_PATH = "/events"
DEFAULT_CATEGORIES_PATH = "/categories"
DEFAULT_TIMEOUT_SECONDS = 60.0
DEFAULT_CONNECT_TIMEOUT_SECONDS = 10.0
DEFAULT_RETRIEVAL_INTERVAL_SECONDS = 3600
DEFAULT_USER_AGENT = "VIGIFEU-DZ-EONET/1.0 (+https://eonet.gsfc.nasa.gov)"

CATALOGUE_NATURE_NOTE = (
    "NASA EONET is a curated natural-event catalogue. It is not a thermal "
    "detection feed, not a fire-perimeter product, and not a replacement for "
    "NASA FIRMS."
)

OPEN_EVENT_NOTE = (
    "An EONET event with open status means the catalogue entry has not been "
    "closed. It does NOT prove that a fire is actively burning at the current "
    "moment or at the API retrieval time."
)

GEOMETRY_NOTE = (
    "EONET geometry locates or describes an event. Unless the original source "
    "explicitly provides a perimeter, treat Polygon geometry as a contextual "
    "footprint, not a precise fire perimeter."
)

BOUNDARY_NOTE = (
    "Algeria filtering uses the requested bounding box as an initial spatial "
    "filter. A bounding-box match does not prove that an event intersects "
    "Algeria's exact national boundary. No verified national-boundary dataset "
    "is currently wired into this integration."
)

ATTRIBUTION_NOTE = (
    "Source: NASA EONET (Earth Observatory Natural Event Tracker), NASA "
    "Earth Science Data and Information System. See "
    "https://eonet.gsfc.nasa.gov/ for documentation and attribution guidance."
)

SYNC_NOTE = (
    "Event synchronization is keyed by the original EONET event ID. Historical "
    "raw and normalized snapshots are preserved; only the sync-state pointer is "
    "updated. An EONET event is never automatically merged with a FIRMS "
    "incident."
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


def _env_int(name: str, default: int, *, minimum: int = 0) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        value = int(raw)
    except ValueError:
        return default
    return value if value >= minimum else default


def default_data_root() -> Path:
    """Return the project data directory.

    ``NASA_EONET_DATA_ROOT`` can point the integration at another data root
    (useful for tests or deployments). By default it resolves to
    ``<repository>/data``.
    """

    configured = os.getenv("NASA_EONET_DATA_ROOT")
    if configured:
        return Path(configured).expanduser().resolve()
    return (Path(__file__).resolve().parents[2] / "data").resolve()


@dataclass(frozen=True, slots=True)
class EonetConfig:
    """Immutable configuration for retrieval, normalization and storage."""

    base_url: str = DEFAULT_BASE_URL
    events_path: str = DEFAULT_EVENTS_PATH
    categories_path: str = DEFAULT_CATEGORIES_PATH
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS
    connect_timeout_seconds: float = DEFAULT_CONNECT_TIMEOUT_SECONDS
    retrieval_interval_seconds: int = DEFAULT_RETRIEVAL_INTERVAL_SECONDS
    user_agent: str = DEFAULT_USER_AGENT
    data_root: Path = field(default_factory=default_data_root)

    @property
    def events_endpoint(self) -> str:
        return f"{self.base_url.rstrip('/')}/{self.events_path.lstrip('/')}"

    @property
    def categories_endpoint(self) -> str:
        return f"{self.base_url.rstrip('/')}/{self.categories_path.lstrip('/')}"

    @classmethod
    def from_env(cls) -> "EonetConfig":
        return cls(
            base_url=os.getenv("NASA_EONET_BASE_URL", DEFAULT_BASE_URL),
            events_path=os.getenv("NASA_EONET_EVENTS_PATH", DEFAULT_EVENTS_PATH),
            categories_path=os.getenv(
                "NASA_EONET_CATEGORIES_PATH", DEFAULT_CATEGORIES_PATH
            ),
            timeout_seconds=_env_float(
                "NASA_EONET_TIMEOUT_SECONDS", DEFAULT_TIMEOUT_SECONDS
            ),
            connect_timeout_seconds=_env_float(
                "NASA_EONET_CONNECT_TIMEOUT_SECONDS",
                DEFAULT_CONNECT_TIMEOUT_SECONDS,
            ),
            retrieval_interval_seconds=_env_int(
                "NASA_EONET_RETRIEVAL_INTERVAL_SECONDS",
                DEFAULT_RETRIEVAL_INTERVAL_SECONDS,
                minimum=1,
            ),
            user_agent=os.getenv("NASA_EONET_USER_AGENT", DEFAULT_USER_AGENT),
            data_root=default_data_root(),
        )
