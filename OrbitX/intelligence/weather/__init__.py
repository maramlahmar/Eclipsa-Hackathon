"""NASA POWER historical hourly weather integration.

This package retrieves, normalises and stores historical hourly weather data
from the NASA POWER point API.  It does not provide future weather forecasts
and does not implement fire-risk or UAV-feasibility calculations.
"""

from .api_connector import NasaPowerConnector
from .exceptions import (
    InvalidDateRangeError,
    InvalidNasaPowerResponseError,
    MissingWeatherParametersError,
    NasaPowerConnectionError,
    NasaPowerError,
    NasaPowerHTTPError,
    NasaPowerTimeoutError,
    NoWeatherObservationsError,
    UnexpectedUnitsError,
)
from .schemas import (
    DEFAULT_PARAMETERS,
    GeoCoordinates,
    HistoricalDateRange,
    HourlyWeatherSeries,
    NasaPowerApiResponse,
    RetrievalMetadata,
    SourceMetadata,
    StoredDataReference,
    WeatherObservation,
    WeatherParameter,
    WeatherRequest,
    WeatherTemporalClassification,
    WeatherUnits,
)
from .service import NasaPowerWeatherService
from .settings import NasaPowerConfig

__all__ = [
    "DEFAULT_PARAMETERS",
    "GeoCoordinates",
    "HistoricalDateRange",
    "HourlyWeatherSeries",
    "InvalidDateRangeError",
    "InvalidNasaPowerResponseError",
    "MissingWeatherParametersError",
    "NasaPowerApiResponse",
    "NasaPowerConfig",
    "NasaPowerConnectionError",
    "NasaPowerConnector",
    "NasaPowerError",
    "NasaPowerHTTPError",
    "NasaPowerTimeoutError",
    "NasaPowerWeatherService",
    "NoWeatherObservationsError",
    "RetrievalMetadata",
    "SourceMetadata",
    "StoredDataReference",
    "UnexpectedUnitsError",
    "WeatherObservation",
    "WeatherParameter",
    "WeatherRequest",
    "WeatherTemporalClassification",
    "WeatherUnits",
]
