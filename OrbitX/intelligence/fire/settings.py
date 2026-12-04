"""Central configuration for the NASA FIRMS fire-detection integration.

The integration reads the raw archive CSVs downloaded from NASA FIRMS,
validates them, normalises the fields and writes deterministic processed
outputs.  It does not cluster detections, score incidents or decide whether a
thermal anomaly is a wildfire; those are P01 responsibilities.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_SOURCE = "NASA_FIRMS"
DEFAULT_DATASET = "fire_detections"
SCHEMA_VERSION = "1.0"

#: Folder names under ``data/01_RAW_DATA/01_NASA_FIRMS/``.
RAW_ROOT_PARTS = ("01_RAW_DATA", "01_NASA_FIRMS")

#: Output root for normalised detections.
PROCESSED_ROOT_PARTS = ("02_PROCESSED_DATA", "SATELLITE", "NASA_FIRMS")

#: MODIS confidence thresholds. FIRMS documentation recommends treating
#: confidence >= 80 as high, and lower values as progressively less certain.
MODIS_HIGH_CONFIDENCE_MIN = 80.0
MODIS_NOMINAL_CONFIDENCE_MIN = 30.0

#: VIIRS confidence classes are ordinal (l/n/h), not probabilities. The score
#: below is a documented ordinal mapping for sorting and comparison only.
VIIRS_CONFIDENCE_SCORES = {"l": 30.0, "n": 60.0, "h": 90.0}

CONFIDENCE_CLASSES = ("low", "nominal", "high", "unknown")

FIRE_TYPE_LABELS = {
    0: "presumed_vegetation_fire",
    1: "active_volcano",
    2: "other_static_land_source",
    3: "offshore",
}
UNKNOWN_FIRE_TYPE = "unknown"

DATA_NATURE_NOTE = (
    "NASA FIRMS archive values are satellite thermal-anomaly detections, not "
    "confirmed wildfires. A detection may come from agriculture, industry or "
    "another heat source. P01 must cluster observations, check temporal "
    "persistence and evaluate competing hypotheses before any incident is "
    "described as a potential wildfire."
)

FORECAST_LIMITATION_NOTE = (
    "FIRMS archive files are historical observations. They are not a current "
    "fire perimeter, a future spread forecast or live telemetry. Archive "
    "latency differs by product and must be stated alongside any use."
)

ATTRIBUTION_NOTE = (
    "Source: NASA FIRMS (Fire Information for Resource Management System), "
    "NASA Earth Science Data and Information System. See "
    "https://firms.modaps.eosdis.nasa.gov/ for terms and citation guidance."
)

CONFIDENCE_NOTE = (
    "MODIS confidence is a 0-100 value. VIIRS confidence is the ordinal class "
    "l/n/h. The numeric score stored for VIIRS (30/60/90) is an ordinal "
    "mapping for sorting only, never a calibrated probability."
)


@dataclass(frozen=True, slots=True)
class ProductSpec:
    """Static description of one FIRMS archive product."""

    code: str
    folder: str
    label: str
    confidence_scale: str
    satellites: tuple[str, ...]
    instruments: tuple[str, ...]


PRODUCT_SPECS: dict[str, ProductSpec] = {
    "MODIS": ProductSpec(
        code="MODIS",
        folder="MODIS",
        label="MODIS (Terra/Aqua) Collection 6.1",
        confidence_scale="modis_0_100",
        satellites=("Terra", "Aqua"),
        instruments=("MODIS",),
    ),
    "VIIRS_NOAA20": ProductSpec(
        code="VIIRS_NOAA20",
        folder="VIIRS_NOAA20",
        label="VIIRS NOAA-20 (J1) Collection 2",
        confidence_scale="viirs_l_n_h",
        satellites=("N20", "NOAA-20"),
        instruments=("VIIRS",),
    ),
    "VIIRS_NOAA21": ProductSpec(
        code="VIIRS_NOAA21",
        folder="VIIRS_NOAA21",
        label="VIIRS NOAA-21 (J2) Collection 2",
        confidence_scale="viirs_l_n_h",
        satellites=("N21", "NOAA-21"),
        instruments=("VIIRS",),
    ),
    "VIIRS_SNPP": ProductSpec(
        code="VIIRS_SNPP",
        folder="VIIRS_SNPP",
        label="VIIRS Suomi NPP Collection 2",
        confidence_scale="viirs_l_n_h",
        satellites=("SNPP", "S-NPP"),
        instruments=("VIIRS", "SNPP"),
    ),
}

PRODUCT_CODES: tuple[str, ...] = tuple(PRODUCT_SPECS)

#: Required columns in a FIRMS archive CSV.
REQUIRED_COLUMNS: tuple[str, ...] = (
    "latitude",
    "longitude",
    "brightness",
    "scan",
    "track",
    "acq_date",
    "acq_time",
    "satellite",
    "instrument",
    "confidence",
    "version",
    "bright_t31",
    "frp",
    "daynight",
    "type",
)

#: Column order of the normalised processed output.
NORMALIZED_COLUMNS: tuple[str, ...] = (
    "detection_id",
    "product",
    "acq_datetime_utc",
    "acq_date",
    "acq_time_utc",
    "latitude",
    "longitude",
    "satellite",
    "instrument",
    "confidence_raw",
    "confidence_scale",
    "confidence_score",
    "confidence_class",
    "brightness_k",
    "bright_t31_k",
    "frp_mw",
    "scan_km",
    "track_km",
    "daynight",
    "fire_type_code",
    "fire_type_label",
    "is_presumed_vegetation_fire",
    "firms_version",
    "source_product",
)


def default_data_root() -> Path:
    """Return the project data directory.

    ``FIRMS_DATA_ROOT`` can point the integration at another data root
    (useful for tests or deployments). By default it resolves to
    ``<repository>/data``.
    """

    configured = os.getenv("FIRMS_DATA_ROOT")
    if configured:
        return Path(configured).expanduser().resolve()
    return (Path(__file__).resolve().parents[2] / "data").resolve()


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        value = int(raw)
    except ValueError:
        return default
    return value if value > 0 else default


@dataclass(frozen=True, slots=True)
class FirmsConfig:
    """Immutable configuration for FIRMS validation and storage."""

    data_root: Path = field(default_factory=default_data_root)
    products: tuple[str, ...] = PRODUCT_CODES
    gzip_compression_level: int = 6
    modis_nominal_confidence_min: float = MODIS_NOMINAL_CONFIDENCE_MIN
    modis_high_confidence_min: float = MODIS_HIGH_CONFIDENCE_MIN

    def product_spec(self, product: str) -> ProductSpec:
        try:
            return PRODUCT_SPECS[product]
        except KeyError:
            from .exceptions import UnknownProductError

            raise UnknownProductError(product) from None

    @property
    def raw_root(self) -> Path:
        return self.data_root.joinpath(*RAW_ROOT_PARTS)

    @property
    def processed_root(self) -> Path:
        return self.data_root.joinpath(*PROCESSED_ROOT_PARTS)

    @classmethod
    def from_env(cls) -> "FirmsConfig":
        return cls(
            data_root=default_data_root(),
            gzip_compression_level=_env_int("FIRMS_GZIP_LEVEL", 6),
        )
