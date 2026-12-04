"""Pydantic schemas for USDA FIRMS fire-detection ingestion.

Pydantic is used for metadata and provenance. The detection table itself is a
pandas DataFrame in :mod:`intelligence.fire.loader` because the archive files
contain up to hundreds of thousands of rows; converting every row to a model
would add a large memory and time cost without improving the CSV output.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .settings import (
    ATTRIBUTION_NOTE,
    CONFIDENCE_NOTE,
    DATA_NATURE_NOTE,
    FORECAST_LIMITATION_NOTE,
    FIRE_TYPE_LABELS,
    NORMALIZED_COLUMNS,
    PRODUCT_CODES,
    SCHEMA_VERSION,
)


class FireProduct(str, Enum):
    """Supported NASA FIRMS archive products."""

    MODIS = "MODIS"
    VIIRS_NOAA20 = "VIIRS_NOAA20"
    VIIRS_NOAA21 = "VIIRS_NOAA21"
    VIIRS_SNPP = "VIIRS_SNPP"


assert tuple(item.value for item in FireProduct) == PRODUCT_CODES, (
    "settings.PRODUCT_CODES must match the FireProduct enum"
)


def _ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


class RawFileReference(BaseModel):
    """The immutable source CSV used for an ingestion run."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    path: str = Field(..., description="Path relative to the data root.")
    sha256: str
    size_bytes: int = Field(..., ge=0)
    modified_at_utc: datetime
    product: FireProduct

    @field_validator("modified_at_utc")
    @classmethod
    def _normalise_timestamp(cls, value: datetime) -> datetime:
        return _ensure_utc(value)


class ProcessedFileReference(BaseModel):
    """A generated normalised output file."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    path: str = Field(..., description="Path relative to the data root.")
    sha256: str
    size_bytes: int = Field(..., ge=0)
    generated_at_utc: datetime

    @field_validator("generated_at_utc")
    @classmethod
    def _normalise_timestamp(cls, value: datetime) -> datetime:
        return _ensure_utc(value)


class DateRange(BaseModel):
    """Inclusive UTC calendar-date range of the detections."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    start: date
    end: date

    @model_validator(mode="after")
    def _validate_order(self) -> "DateRange":
        if self.end < self.start:
            raise ValueError("end date must be on or after start date")
        return self


class BoundingBox(BaseModel):
    """Geographic extent of the detections in WGS84 decimal degrees."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, frozen=True)

    min_latitude: float = Field(..., ge=-90.0, le=90.0)
    min_longitude: float = Field(..., ge=-180.0, le=180.0)
    max_latitude: float = Field(..., ge=-90.0, le=90.0)
    max_longitude: float = Field(..., ge=-180.0, le=180.0)

    @model_validator(mode="after")
    def _validate_order(self) -> "BoundingBox":
        if self.max_latitude < self.min_latitude:
            raise ValueError("max_latitude must be on or after min_latitude")
        if self.max_longitude < self.min_longitude:
            raise ValueError("max_longitude must be on or after min_longitude")
        return self


class LoadStats(BaseModel):
    """Counts and distributions produced by one validation pass."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    rows_read: int = Field(..., ge=0)
    rows_written: int = Field(..., ge=0)
    rows_rejected: int = Field(..., ge=0)
    duplicates_removed: int = Field(..., ge=0)
    is_partial: bool = Field(
        default=False,
        description="True when --limit restricted this run; such output is never current.",
    )
    rejected_reasons: dict[str, int] = Field(default_factory=dict)
    date_range: DateRange | None = None
    bounding_box: BoundingBox | None = None
    confidence_class_counts: dict[str, int] = Field(default_factory=dict)
    daynight_counts: dict[str, int] = Field(default_factory=dict)
    fire_type_counts: dict[str, int] = Field(default_factory=dict)
    unexpected_confidence_values: int = Field(default=0, ge=0)


class ColumnDefinition(BaseModel):
    """One column of the normalised detection table."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str
    unit: str | None = None
    description: str


class DatasetMetadata(BaseModel):
    """Provenance and quality metadata for one normalised dataset."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: str = SCHEMA_VERSION
    source: Literal["NASA_FIRMS"] = "NASA_FIRMS"
    dataset: Literal["fire_detections"] = "fire_detections"
    product: FireProduct
    product_label: str
    confidence_scale: str
    is_operational: Literal[False] = False
    requires_human_review: Literal[True] = True
    raw_file: RawFileReference
    processed_file: ProcessedFileReference | None = None
    stats: LoadStats
    columns: list[ColumnDefinition]
    notes: list[str] = Field(default_factory=list)
    generated_at_utc: datetime

    @field_validator("generated_at_utc")
    @classmethod
    def _normalise_timestamp(cls, value: datetime) -> datetime:
        return _ensure_utc(value)

    def to_serializable_dict(self) -> dict[str, object]:
        return self.model_dump(mode="json")


class IngestionResult(BaseModel):
    """Summary returned by the ingestion service for one product."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    product: FireProduct
    skipped: bool = False
    rows_read: int = Field(..., ge=0)
    rows_written: int = Field(..., ge=0)
    rows_rejected: int = Field(..., ge=0)
    duplicates_removed: int = Field(..., ge=0)
    raw_path: str
    processed_path: str | None = None
    metadata_path: str | None = None


#: Definitions written into the dataset metadata. Keep in sync with
#: ``settings.NORMALIZED_COLUMNS``.
COLUMN_DEFINITIONS: tuple[ColumnDefinition, ...] = (
    ColumnDefinition(
        name="detection_id",
        description="Stable 16-hex fingerprint of one raw detection.",
    ),
    ColumnDefinition(name="product", description="FIRMS product code."),
    ColumnDefinition(
        name="acq_datetime_utc",
        unit="ISO 8601 UTC",
        description="Acquisition timestamp built from acq_date and acq_time.",
    ),
    ColumnDefinition(
        name="acq_date",
        unit="YYYY-MM-DD",
        description="Original FIRMS acquisition date (UTC).",
    ),
    ColumnDefinition(
        name="acq_time_utc",
        unit="HHMM",
        description="Original FIRMS acquisition time (UTC).",
    ),
    ColumnDefinition(
        name="latitude",
        unit="decimal degrees",
        description="Detection latitude, WGS84.",
    ),
    ColumnDefinition(
        name="longitude",
        unit="decimal degrees",
        description="Detection longitude, WGS84.",
    ),
    ColumnDefinition(name="satellite", description="Platform code."),
    ColumnDefinition(name="instrument", description="Sensor code."),
    ColumnDefinition(
        name="confidence_raw",
        description="Confidence exactly as supplied by FIRMS.",
    ),
    ColumnDefinition(
        name="confidence_scale",
        description="Either modis_0_100 or viirs_l_n_h.",
    ),
    ColumnDefinition(
        name="confidence_score",
        unit="0-100 ordinal",
        description=(
            "MODIS confidence value, or the ordinal VIIRS mapping l=30, "
            "n=60, h=90. Never a calibrated probability."
        ),
    ),
    ColumnDefinition(
        name="confidence_class",
        description="low, nominal, high or unknown.",
    ),
    ColumnDefinition(name="brightness_k", unit="K", description="Brightness temperature."),
    ColumnDefinition(
        name="bright_t31_k",
        unit="K",
        description="Brightness temperature at 31 micrometres.",
    ),
    ColumnDefinition(name="frp_mw", unit="MW", description="Fire Radiative Power."),
    ColumnDefinition(name="scan_km", unit="km", description="Along-scan pixel size."),
    ColumnDefinition(name="track_km", unit="km", description="Along-track pixel size."),
    ColumnDefinition(
        name="daynight",
        description="D for daytime, N for nighttime.",
    ),
    ColumnDefinition(
        name="fire_type_code",
        unit="integer",
        description="FIRMS type code.",
    ),
    ColumnDefinition(
        name="fire_type_label",
        description=(
            "presumed_vegetation_fire, active_volcano, "
            "other_static_land_source, offshore or unknown."
        ),
    ),
    ColumnDefinition(
        name="is_presumed_vegetation_fire",
        description="True when the FIRMS type code is 0.",
    ),
    ColumnDefinition(name="firms_version", description="FIRMS processing version."),
    ColumnDefinition(name="source_product", description="Original product code."),
)

assert tuple(item.name for item in COLUMN_DEFINITIONS) == NORMALIZED_COLUMNS, (
    "Column definitions must match NORMALIZED_COLUMNS"
)

#: Fire-type labels are also exposed for documentation and tests.
FIRE_TYPE_LABEL_LOOKUP = dict(FIRE_TYPE_LABELS)

DEFAULT_NOTES: tuple[str, ...] = (
    DATA_NATURE_NOTE,
    FORECAST_LIMITATION_NOTE,
    CONFIDENCE_NOTE,
    ATTRIBUTION_NOTE,
)
