"""Configuration and provenance constants for Geofabrik/OpenStreetMap data.

The pipeline reads organizer-provided extracts in place.  It never edits,
renames or deletes source files.  Processed layers are written below the
existing ``data/02_PROCESSED_DATA/GEOSPATIAL/`` tree.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from intelligence.eonet.geometry import ALGERIA_BBOX


DATA_SOURCE = "Geofabrik / OpenStreetMap"
LICENSE_NAME = "Open Database License (ODbL) 1.0"
LICENSE_URL = "https://www.openstreetmap.org/copyright"
ATTRIBUTION = "© OpenStreetMap contributors"
ATTRIBUTION_URL = "https://www.openstreetmap.org/copyright"
GEOFABRIK_URL = "https://download.geofabrik.de/africa/algeria.html"

#: The supplied Algeria bounding box is an initial spatial filter only.  It is
#: not an authoritative national boundary.
ALGERIA_BBOX_NOTE = (
    "The Algeria bounding box is an initial spatial filter only. It does not "
    "prove that a feature lies inside Algeria's exact national boundary."
)

#: Algeria spans more than one UTM zone.  This equal-area Albers projection is
#: a better default for optional area/length calculations than Web Mercator.
ALGERIA_EQUAL_AREA_CRS = (
    "+proj=aea +lat_1=20 +lat_2=35 +lat_0=28 +lon_0=2 "
    "+datum=WGS84 +units=m +no_defs"
)

COMPLETENESS_NOTE = (
    "OpenStreetMap is community-maintained. A missing feature means only that "
    "it is not mapped in this extract; it is not evidence that the real-world "
    "infrastructure does not exist."
)

UNAVAILABLE_NOTE = (
    "An unavailable or empty layer means no matching features were extracted "
    "from the supplied source. It does not prove that the category is absent "
    "from Algeria."
)

P01_NOTE = (
    "Forest, vegetation, settlement and land-use context supports incident "
    "classification. It does not independently confirm a wildfire."
)

P02_NOTE = (
    "Settlements, healthcare, roads, forests, protected areas and other mapped "
    "assets are exposure context, not a validated threat assessment."
)

P04_NOTE = (
    "Roads and mapped airfields are geographical context only. An airport or "
    "open mapped area is not an authorised UAV launch site, and this pipeline "
    "does not perform flight authorisation."
)

P05_NOTE = (
    "Geographical context can inform reconnaissance planning. The existing "
    "coverage-planning algorithm is deliberately not modified."
)

DEFAULT_CHUNK_SIZE = 50_000
DEFAULT_AUDIT_SAMPLE_LIMIT = 10_000
DEFAULT_OUTPUT_FILENAME = "vigifeu_geofabrik.gpkg"
DOWNLOAD_PROVENANCE_FILENAME = ".geofabrik_download.json"

SOURCE_EXTENSIONS = {
    ".osm.pbf",
    ".osm",
    ".osh",
    ".pbf",
    ".gpkg",
    ".shp",
    ".geojson",
    ".json",
    ".zip",
}

OSM_EXTENSIONS = {".osm.pbf", ".osm", ".osh", ".pbf"}


def default_data_root() -> Path:
    """Return the data root, allowing tests/deployments to override it."""

    configured = os.getenv("GEOFABRIK_DATA_ROOT")
    if configured:
        return Path(configured).expanduser().resolve()
    return (Path(__file__).resolve().parents[2] / "data").resolve()


def _env_path(name: str, default: Path | None) -> Path | None:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return Path(raw).expanduser().resolve()


def _env_int(name: str, default: int, *, minimum: int = 1) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        value = int(raw)
    except ValueError:
        return default
    return value if value >= minimum else default


@dataclass(frozen=True, slots=True)
class GeofabrikConfig:
    """Immutable configuration for audit, extraction and storage."""

    data_root: Path = field(default_factory=default_data_root)
    source_root: Path | None = None
    processed_root: Path | None = None
    documentation_root: Path | None = None
    output_filename: str = DEFAULT_OUTPUT_FILENAME
    chunk_size: int = DEFAULT_CHUNK_SIZE
    audit_sample_limit: int = DEFAULT_AUDIT_SAMPLE_LIMIT
    assume_crs_when_missing: str | None = "EPSG:4326"

    @property
    def effective_source_root(self) -> Path:
        return (
            self.source_root
            if self.source_root is not None
            else (self.data_root / "01_RAW_DATA" / "06_GEOFABRIK").resolve()
        )

    @property
    def effective_processed_root(self) -> Path:
        return (
            self.processed_root
            if self.processed_root is not None
            else (
                self.data_root
                / "02_PROCESSED_DATA"
                / "GEOSPATIAL"
                / "GEOFABRIK"
            ).resolve()
        )

    @property
    def effective_documentation_root(self) -> Path:
        return (
            self.documentation_root
            if self.documentation_root is not None
            else (self.data_root / "04_DOCUMENTATION").resolve()
        )

    @property
    def audit_report_path(self) -> Path:
        return (
            self.effective_documentation_root
            / "DATA_SOURCES"
            / "GEOFABRIK_AUDIT.md"
        )

    @property
    def gpkg_path(self) -> Path:
        return self.effective_processed_root / self.output_filename

    @classmethod
    def from_env(cls) -> "GeofabrikConfig":
        data_root = default_data_root()
        return cls(
            data_root=data_root,
            source_root=_env_path("GEOFABRIK_SOURCE_DIR", None),
            processed_root=_env_path("GEOFABRIK_OUTPUT_DIR", None),
            documentation_root=_env_path("GEOFABRIK_DOCUMENTATION_DIR", None),
            output_filename=os.getenv(
                "GEOFABRIK_OUTPUT_FILENAME", DEFAULT_OUTPUT_FILENAME
            ),
            chunk_size=_env_int(
                "GEOFABRIK_CHUNK_SIZE", DEFAULT_CHUNK_SIZE, minimum=1
            ),
            audit_sample_limit=_env_int(
                "GEOFABRIK_AUDIT_SAMPLE_LIMIT",
                DEFAULT_AUDIT_SAMPLE_LIMIT,
                minimum=1,
            ),
            assume_crs_when_missing=os.getenv(
                "GEOFABRIK_ASSUME_CRS", "EPSG:4326"
            )
            or None,
        )


__all__ = [
    "ALGERIA_BBOX",
    "ALGERIA_BBOX_NOTE",
    "ALGERIA_EQUAL_AREA_CRS",
    "ATTRIBUTION",
    "ATTRIBUTION_URL",
    "COMPLETENESS_NOTE",
    "DATA_SOURCE",
    "DEFAULT_AUDIT_SAMPLE_LIMIT",
    "DEFAULT_CHUNK_SIZE",
    "DEFAULT_OUTPUT_FILENAME",
    "DOWNLOAD_PROVENANCE_FILENAME",
    "GEOFABRIK_URL",
    "GeofabrikConfig",
    "LICENSE_NAME",
    "LICENSE_URL",
    "OSM_EXTENSIONS",
    "P01_NOTE",
    "P02_NOTE",
    "P04_NOTE",
    "P05_NOTE",
    "SOURCE_EXTENSIONS",
    "UNAVAILABLE_NOTE",
    "default_data_root",
]
