"""Pydantic schemas for NASA POWER historical hourly weather data.

Missing values are deliberately represented as ``None``.  The NASA POWER fill
value (normally ``-999.0``) is never converted to zero.  Observation
timestamps and retrieval timestamps are separate fields.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .settings import (
    DATA_NATURE_NOTE,
    DEFAULT_PARAMETERS,
    FORECAST_LIMITATION_NOTE,
)


class WeatherParameter(str, Enum):
    """NASA POWER parameter identifiers supported by this integration."""

    TEMPERATURE_2M = "T2M"
    RELATIVE_HUMIDITY_2M = "RH2M"
    WIND_SPEED_10M = "WS10M"
    WIND_DIRECTION_10M = "WD10M"
    PRECIPITATION_CORRECTED = "PRECTOTCORR"


#: Requested parameters, in the order documented by the task.
SUPPORTED_PARAMETERS: tuple[str, ...] = tuple(item.value for item in WeatherParameter)


class WeatherTemporalClassification(str, Enum):
    """What kind of data a series represents.

    NASA POWER never produces the third category; future forecast data is not
    provided by this integration.
    """

    HISTORICAL = "historical_estimate"
    MOST_RECENT_AVAILABLE = "most_recent_available_estimate"


PARAMETER_DEFINITIONS: dict[str, dict[str, str | None]] = {
    WeatherParameter.TEMPERATURE_2M.value: {
        "meaning": "Temperature at 2 metres above ground",
        "measurement_height": "2 m above ground",
        "normalized_units": "°C",
        "meteorological_convention": None,
    },
    WeatherParameter.RELATIVE_HUMIDITY_2M.value: {
        "meaning": "Relative humidity at 2 metres above ground",
        "measurement_height": "2 m above ground",
        "normalized_units": "%",
        "meteorological_convention": None,
    },
    WeatherParameter.WIND_SPEED_10M.value: {
        "meaning": "Wind speed at 10 metres above ground",
        "measurement_height": "10 m above ground",
        "normalized_units": "m/s",
        "meteorological_convention": None,
    },
    WeatherParameter.WIND_DIRECTION_10M.value: {
        "meaning": "Wind direction at 10 metres above ground",
        "measurement_height": "10 m above ground",
        "normalized_units": "degrees",
        "meteorological_convention": (
            "Meteorological convention: the direction the wind comes FROM"
        ),
    },
    WeatherParameter.PRECIPITATION_CORRECTED.value: {
        "meaning": "Corrected precipitation rate",
        "measurement_height": None,
        "normalized_units": "mm/hour",
        "meteorological_convention": None,
    },
}

#: Accepted API unit spellings and their canonical normalised unit.
ACCEPTED_API_UNITS: dict[str, dict[str, str]] = {
    WeatherParameter.TEMPERATURE_2M.value: {
        "C": "°C",
        "°C": "°C",
        "degC": "°C",
        "degrees Celsius": "°C",
    },
    WeatherParameter.RELATIVE_HUMIDITY_2M.value: {
        "%": "%",
        "percent": "%",
    },
    WeatherParameter.WIND_SPEED_10M.value: {
        "m/s": "m/s",
        "m s-1": "m/s",
    },
    WeatherParameter.WIND_DIRECTION_10M.value: {
        "Degrees": "degrees",
        "degrees": "degrees",
        "degree": "degrees",
    },
    WeatherParameter.PRECIPITATION_CORRECTED.value: {
        "mm/hour": "mm/hour",
        "mm/hr": "mm/hour",
    },
}


def _ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


class GeoCoordinates(BaseModel):
    """Geographic coordinates with range validation."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, frozen=True)

    latitude: float = Field(
        ...,
        ge=-90.0,
        le=90.0,
        description="Latitude in decimal degrees (WGS84), -90 to 90.",
    )
    longitude: float = Field(
        ...,
        ge=-180.0,
        le=180.0,
        description="Longitude in decimal degrees (WGS84), -180 to 180.",
    )


class HistoricalDateRange(BaseModel):
    """Inclusive historical date range in UTC calendar dates."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    start: date = Field(..., description="First requested UTC date (YYYY-MM-DD).")
    end: date = Field(..., description="Last requested UTC date (YYYY-MM-DD).")

    @model_validator(mode="after")
    def _validate_order(self) -> "HistoricalDateRange":
        if self.end < self.start:
            raise ValueError("end date must be on or after start date")
        return self


class WeatherRequest(BaseModel):
    """A validated request for historical hourly weather data."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    coordinates: GeoCoordinates
    date_range: HistoricalDateRange


class WeatherUnits(BaseModel):
    """Canonical units used by the normalised observations."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    temperature: str = "°C"
    relative_humidity: str = "%"
    wind_speed: str = "m/s"
    wind_direction: str = "degrees (meteorological: direction wind comes FROM)"
    precipitation: str = "mm/hour"


class WeatherParameterMetadata(BaseModel):
    """Metadata for one requested parameter, preserving the API values."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    parameter: WeatherParameter
    api_units: str
    normalized_units: str
    api_long_name: str | None = None
    meaning: str
    measurement_height: str | None = None
    meteorological_convention: str | None = None


class ApiGeometry(BaseModel):
    """Geometry block returned by the NASA POWER point endpoint."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, frozen=True)

    type: str = "Point"
    longitude: float
    latitude: float
    site_elevation_m: float | None = None
    raw_coordinates: list[float] = Field(default_factory=list)


class WeatherObservation(BaseModel):
    """One UTC hourly observation.

    Any value not supplied by the API remains ``None``.  Zero is a valid
    measurement (for example no precipitation) and is never replaced.
    """

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, frozen=True)

    timestamp_utc: datetime = Field(
        ...,
        description="Start of the UTC hour, as returned by NASA POWER.",
    )
    temperature_c: float | None = None
    relative_humidity_percent: float | None = None
    wind_speed_ms: float | None = None
    wind_direction_degrees: float | None = None
    precipitation_mm_per_hour: float | None = None

    @field_validator("timestamp_utc")
    @classmethod
    def _normalise_timestamp(cls, value: datetime) -> datetime:
        return _ensure_utc(value)

    @field_validator("wind_direction_degrees")
    @classmethod
    def _validate_direction(cls, value: float | None) -> float | None:
        if value is not None and not (0.0 <= value <= 360.0):
            raise ValueError("wind direction must be between 0 and 360 degrees")
        return value


class SourceMetadata(BaseModel):
    """Provenance and source metadata preserved from the API response."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source: Literal["NASA_POWER"] = "NASA_POWER"
    provider_name: str = "NASA POWER"
    dataset_name: str = "NASA POWER Hourly Point API"
    endpoint: str
    api_name: str | None = None
    api_version: str | None = None
    community: str
    requested_parameters: list[WeatherParameter]
    request_parameters: dict[str, str] = Field(default_factory=dict)
    parameter_metadata: dict[str, WeatherParameterMetadata]
    data_sources: list[str] = Field(default_factory=list)
    source_title: str | None = None
    time_standard: Literal["UTC"] = "UTC"
    fill_value: float | None = None
    requested_period: HistoricalDateRange
    returned_period: HistoricalDateRange | None = None
    api_geometry: ApiGeometry | None = None
    api_messages: list[Any] = Field(default_factory=list)
    processing_latency: str
    data_nature: str = DATA_NATURE_NOTE
    attribution: str


class RetrievalMetadata(BaseModel):
    """When and how the response was retrieved.

    This is separate from observation timestamps on purpose.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    retrieved_at_utc: datetime
    request_url: str
    status_code: int

    @field_validator("retrieved_at_utc")
    @classmethod
    def _normalise_timestamp(cls, value: datetime) -> datetime:
        return _ensure_utc(value)


class StoredDataReference(BaseModel):
    """Reference to a preserved raw or normalised file."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: Literal["raw_json", "normalized_json"]
    path: str = Field(
        ...,
        description="Path relative to the configured data root.",
    )
    sha256: str
    size_bytes: int = Field(..., ge=0)
    stored_at_utc: datetime

    @field_validator("stored_at_utc")
    @classmethod
    def _normalise_timestamp(cls, value: datetime) -> datetime:
        return _ensure_utc(value)


class HourlyWeatherSeries(BaseModel):
    """A validated, normalised hourly weather series."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    coordinates: GeoCoordinates
    observations: list[WeatherObservation]
    units: WeatherUnits = Field(default_factory=WeatherUnits)
    source: SourceMetadata
    retrieval: RetrievalMetadata
    data_classification: WeatherTemporalClassification
    is_forecast: Literal[False] = False
    future_forecast_supported: Literal[False] = False
    forecast_limitation: str = FORECAST_LIMITATION_NOTE
    observation_count: int = Field(..., ge=0)
    missing_value_counts: dict[str, int] = Field(default_factory=dict)
    latest_available_observation_at_utc: datetime | None = None
    raw_response: dict[str, Any] = Field(
        default_factory=dict,
        repr=False,
        description=(
            "The original parsed NASA POWER payload, preserved in memory. "
            "It is excluded from the normalised file on disk to keep raw and "
            "processed data separate."
        ),
    )
    raw_response_reference: StoredDataReference | None = None
    processed_output_reference: StoredDataReference | None = None

    @field_validator("latest_available_observation_at_utc")
    @classmethod
    def _normalise_latest_timestamp(cls, value: datetime | None) -> datetime | None:
        return _ensure_utc(value) if value is not None else None

    @model_validator(mode="after")
    def _validate_series(self) -> "HourlyWeatherSeries":
        if self.data_classification == WeatherTemporalClassification.HISTORICAL:
            pass
        elif (
            self.data_classification
            == WeatherTemporalClassification.MOST_RECENT_AVAILABLE
        ):
            pass
        else:  # pragma: no cover - the enum only has the two values above
            raise ValueError("unsupported temporal classification")

        if self.observation_count != len(self.observations):
            raise ValueError("observation_count must match the observation list")

        if any(
            left.timestamp_utc >= right.timestamp_utc
            for left, right in zip(self.observations, self.observations[1:])
        ):
            raise ValueError("observations must be sorted by ascending timestamp")

        if self.raw_response_reference is not None:
            if self.raw_response_reference.kind != "raw_json":
                raise ValueError("raw_response_reference must reference raw JSON")
        if self.processed_output_reference is not None:
            if self.processed_output_reference.kind != "normalized_json":
                raise ValueError(
                    "processed_output_reference must reference normalised JSON"
                )
        return self

    def to_serializable_dict(self) -> dict[str, Any]:
        """Return the normalised representation written to processed storage.

        The in-memory ``raw_response`` is intentionally excluded; the raw file
        remains the single preserved copy of the original API payload.
        """

        return self.model_dump(mode="json", exclude={"raw_response"})


class NasaPowerApiResponse(BaseModel):
    """Original NASA POWER response plus request/retrieval context."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    request_url: str
    status_code: int
    retrieved_at_utc: datetime
    coordinates: GeoCoordinates
    requested_period: HistoricalDateRange
    parameters: list[WeatherParameter]
    request_params: dict[str, str] = Field(default_factory=dict)
    payload: dict[str, Any]
    raw_text: str = Field(
        ...,
        repr=False,
        description="Exact response body text, used to preserve the raw JSON.",
    )
    response_headers: dict[str, str] = Field(default_factory=dict)

    @field_validator("retrieved_at_utc")
    @classmethod
    def _normalise_timestamp(cls, value: datetime) -> datetime:
        return _ensure_utc(value)


# Keep a single source of truth for the default parameter tuple.
assert DEFAULT_PARAMETERS == SUPPORTED_PARAMETERS, (
    "settings.DEFAULT_PARAMETERS must match the supported weather parameters"
)
