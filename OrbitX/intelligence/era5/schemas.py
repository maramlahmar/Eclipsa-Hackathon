"""Pydantic schemas for ERA5 GRIB metadata and provenance.

The weather table itself is a pandas DataFrame in
:mod:`intelligence.weather.era5.loader`. Pydantic is used for the bounded
metadata payload that accompanies each processed file.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .settings import (
    DEFAULT_NOTES,
    NORMALIZED_COLUMNS,
    SCHEMA_VERSION,
    normalise_period,
)


def _ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


class RawFileReference(BaseModel):
    """The immutable GRIB file used for an ingestion run."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    path: str = Field(..., description="Path relative to the data root.")
    sha256: str
    size_bytes: int = Field(..., ge=0)
    modified_at_utc: datetime
    period: str

    @field_validator("modified_at_utc")
    @classmethod
    def _normalise_timestamp(cls, value: datetime) -> datetime:
        return _ensure_utc(value)

    @field_validator("period")
    @classmethod
    def _validate_period(cls, value: str) -> str:
        return normalise_period(value)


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


class GridDefinition(BaseModel):
    """Regular latitude/longitude grid of the weather fields."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, frozen=True)

    nx: int = Field(..., gt=0, description="Number of longitude points.")
    ny: int = Field(..., gt=0, description="Number of latitude points.")
    resolution_degrees: float = Field(..., gt=0.0)
    min_latitude: float = Field(..., ge=-90.0, le=90.0)
    max_latitude: float = Field(..., ge=-90.0, le=90.0)
    min_longitude: float = Field(..., ge=-180.0, le=180.0)
    max_longitude: float = Field(..., ge=-180.0, le=180.0)

    @model_validator(mode="after")
    def _validate_order(self) -> "GridDefinition":
        if self.max_latitude < self.min_latitude:
            raise ValueError("max_latitude must be on or after min_latitude")
        if self.max_longitude < self.min_longitude:
            raise ValueError("max_longitude must be on or after min_longitude")
        return self

    @property
    def point_count(self) -> int:
        return self.nx * self.ny


class TemporalRange(BaseModel):
    """First and last valid timestamp in the processed table."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    start_utc: datetime
    end_utc: datetime

    @field_validator("start_utc", "end_utc")
    @classmethod
    def _normalise_timestamp(cls, value: datetime) -> datetime:
        return _ensure_utc(value)

    @model_validator(mode="after")
    def _validate_order(self) -> "TemporalRange":
        if self.end_utc < self.start_utc:
            raise ValueError("end_utc must be on or after start_utc")
        return self


class ValueRange(BaseModel):
    """Minimum and maximum of one normalised numeric column."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, frozen=True)

    min: float
    max: float

    @model_validator(mode="after")
    def _validate_order(self) -> "ValueRange":
        if self.max < self.min:
            raise ValueError("max must be greater than or equal to min")
        return self


class LoadStats(BaseModel):
    """Counts, missingness and ranges produced by one normalisation pass."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    timesteps: int = Field(..., ge=0)
    grid_points: int = Field(..., ge=0)
    rows_written: int = Field(..., ge=0)
    is_partial: bool = Field(
        default=False,
        description="True when --limit restricted the run; such output is never current.",
    )
    variables: list[str] = Field(default_factory=list)
    missing_values: dict[str, int] = Field(default_factory=dict)
    value_ranges: dict[str, ValueRange] = Field(default_factory=dict)
    negative_precipitation_values: int = Field(default=0, ge=0)
    temporal_range: TemporalRange
    grid: GridDefinition


class ColumnDefinition(BaseModel):
    """One column of the normalised weather table."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str
    unit: str | None = None
    description: str


class DatasetMetadata(BaseModel):
    """Provenance and quality metadata for one processed ERA5 dataset."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: str = SCHEMA_VERSION
    source: Literal["ERA5"] = "ERA5"
    dataset: Literal["hourly_weather_grid"] = "hourly_weather_grid"
    period: str
    temporal_classification: Literal["historical_reanalysis"] = (
        "historical_reanalysis"
    )
    is_operational: Literal[False] = False
    is_forecast: Literal[False] = False
    requires_human_review: Literal[False] = False
    raw_file: RawFileReference
    processed_file: ProcessedFileReference | None = None
    stats: LoadStats
    columns: list[ColumnDefinition]
    notes: list[str] = Field(default_factory=list)
    generated_at_utc: datetime

    @field_validator("period")
    @classmethod
    def _validate_period(cls, value: str) -> str:
        return normalise_period(value)

    @field_validator("generated_at_utc")
    @classmethod
    def _normalise_timestamp(cls, value: datetime) -> datetime:
        return _ensure_utc(value)

    def to_serializable_dict(self) -> dict[str, object]:
        return self.model_dump(mode="json")


class IngestionResult(BaseModel):
    """Summary returned by the ingestion service for one GRIB file."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    period: str
    skipped: bool = False
    timesteps: int = Field(..., ge=0)
    rows_written: int = Field(..., ge=0)
    variables: list[str] = Field(default_factory=list)
    raw_path: str
    processed_path: str | None = None
    metadata_path: str | None = None


#: Definitions written into the dataset metadata. Keep in sync with
#: ``settings.NORMALIZED_COLUMNS``.
COLUMN_DEFINITIONS: tuple[ColumnDefinition, ...] = (
    ColumnDefinition(
        name="timestamp_utc",
        unit="ISO 8601 UTC",
        description="Valid timestamp of the ERA5 field (end of the accumulation hour for precipitation).",
    ),
    ColumnDefinition(
        name="latitude",
        unit="decimal degrees",
        description="Grid-cell centre latitude, WGS84.",
    ),
    ColumnDefinition(
        name="longitude",
        unit="decimal degrees",
        description="Grid-cell centre longitude, WGS84.",
    ),
    ColumnDefinition(
        name="temperature_c",
        unit="degrees Celsius",
        description="2 metre temperature converted from kelvin.",
    ),
    ColumnDefinition(
        name="wind_u_ms",
        unit="m/s",
        description="10 metre eastward wind component.",
    ),
    ColumnDefinition(
        name="wind_v_ms",
        unit="m/s",
        description="10 metre northward wind component.",
    ),
    ColumnDefinition(
        name="wind_speed_ms",
        unit="m/s",
        description="Wind speed derived from the u and v components.",
    ),
    ColumnDefinition(
        name="wind_direction_degrees",
        unit="degrees",
        description="Direction the wind comes FROM, clockwise from true north; null when speed is zero.",
    ),
    ColumnDefinition(
        name="precipitation_mm",
        unit="mm/hour",
        description="Precipitation accumulated over the hour ending at timestamp_utc.",
    ),
)

assert tuple(item.name for item in COLUMN_DEFINITIONS) == NORMALIZED_COLUMNS, (
    "Column definitions must match NORMALIZED_COLUMNS"
)

DEFAULT_METADATA_NOTES: tuple[str, ...] = DEFAULT_NOTES
