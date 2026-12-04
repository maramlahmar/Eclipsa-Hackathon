"""Reusable NASA POWER historical hourly weather service.

The service is intentionally independent from P01/P02/P04/P06 calculations.
It retrieves, validates, normalises and persists weather data only.  It never
turns a historical observation into a forecast or a live measurement.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from datetime import date, datetime, timedelta, timezone
from typing import Any

from .api_connector import NasaPowerConnector
from .exceptions import (
    InvalidDateRangeError,
    InvalidNasaPowerResponseError,
    MissingWeatherParametersError,
    NoWeatherObservationsError,
    UnexpectedUnitsError,
)
from .schemas import (
    ACCEPTED_API_UNITS,
    PARAMETER_DEFINITIONS,
    ApiGeometry,
    GeoCoordinates,
    HistoricalDateRange,
    HourlyWeatherSeries,
    NasaPowerApiResponse,
    RetrievalMetadata,
    SourceMetadata,
    WeatherObservation,
    WeatherParameter,
    WeatherParameterMetadata,
    WeatherRequest,
    WeatherTemporalClassification,
    WeatherUnits,
)
from .settings import (
    ATTRIBUTION_NOTE,
    DATA_NATURE_NOTE,
    MIN_HOURLY_DATE,
    PROCESSING_LATENCY_NOTE,
    NasaPowerConfig,
)
from .storage import NasaPowerWeatherStore


class NasaPowerWeatherService:
    """Retrieve and normalise NASA POWER historical hourly weather."""

    def __init__(
        self,
        config: NasaPowerConfig | None = None,
        connector: NasaPowerConnector | None = None,
        store: NasaPowerWeatherStore | None = None,
    ) -> None:
        self.config = config or NasaPowerConfig.from_env()
        self.connector = connector or NasaPowerConnector(config=self.config)
        self.store = store or NasaPowerWeatherStore(data_root=self.config.data_root)

    async def get_hourly_weather(
        self,
        latitude: float,
        longitude: float,
        start: date,
        end: date,
        *,
        persist: bool = True,
    ) -> HourlyWeatherSeries:
        """Return validated hourly weather for arbitrary coordinates.

        Parameters are inclusive UTC calendar dates.  The method rejects dates
        after the current UTC date because NASA POWER cannot provide future
        forecasts.
        """

        request = WeatherRequest(
            coordinates=GeoCoordinates(latitude=latitude, longitude=longitude),
            date_range=HistoricalDateRange(start=start, end=end),
        )
        self._validate_supported_period(request.date_range)

        response = await self.connector.fetch_hourly(
            latitude=request.coordinates.latitude,
            longitude=request.coordinates.longitude,
            start=request.date_range.start,
            end=request.date_range.end,
        )
        series = self.normalize_response(response, request)

        if persist:
            raw_reference = self.store.save_raw_response(response)
            series = series.model_copy(
                update={"raw_response_reference": raw_reference}
            )
            processed_reference = self.store.save_normalized_series(series)
            series = series.model_copy(
                update={"processed_output_reference": processed_reference}
            )

        return series

    def normalize_response(
        self,
        response: NasaPowerApiResponse,
        request: WeatherRequest | None = None,
    ) -> HourlyWeatherSeries:
        """Normalise a preserved NASA POWER response into validated models."""

        if request is None:
            request = WeatherRequest(
                coordinates=response.coordinates,
                date_range=response.requested_period,
            )

        payload = response.payload
        properties = payload.get("properties")
        if not isinstance(properties, Mapping):
            raise InvalidNasaPowerResponseError(
                "NASA POWER response is missing properties"
            )

        parameter_block = properties.get("parameter")
        if not isinstance(parameter_block, Mapping):
            raise InvalidNasaPowerResponseError(
                "NASA POWER response is missing properties.parameter"
            )

        requested_parameters = response.parameters
        missing_parameters = [
            parameter.value
            for parameter in requested_parameters
            if parameter.value not in parameter_block
        ]
        if missing_parameters:
            raise MissingWeatherParametersError(missing_parameters)

        header = payload.get("header")
        if not isinstance(header, Mapping):
            raise InvalidNasaPowerResponseError(
                "NASA POWER response is missing header metadata"
            )

        time_standard = header.get("time_standard", "UTC")
        if time_standard != "UTC":
            raise InvalidNasaPowerResponseError(
                f"Expected UTC time standard, received {time_standard!r}"
            )

        fill_value = self._coerce_fill_value(header.get("fill_value"))
        timestamps = self._collect_timestamps(
            parameter_block=parameter_block,
            requested_parameters=requested_parameters,
        )
        if not timestamps:
            raise NoWeatherObservationsError(
                "NASA POWER response contained no hourly observations"
            )

        observations: list[WeatherObservation] = []
        missing_value_counts = {
            parameter.value: 0 for parameter in requested_parameters
        }
        latest_available: datetime | None = None

        for timestamp in timestamps:
            values: dict[str, float | None] = {}
            for parameter in requested_parameters:
                raw_value = parameter_block[parameter.value].get(
                    timestamp.strftime("%Y%m%d%H")
                )
                value, is_missing = self._coerce_value(raw_value, fill_value)
                values[parameter.value] = value
                if is_missing:
                    missing_value_counts[parameter.value] += 1

            if any(value is not None for value in values.values()):
                latest_available = timestamp

            observations.append(
                WeatherObservation(
                    timestamp_utc=timestamp,
                    temperature_c=values.get(WeatherParameter.TEMPERATURE_2M.value),
                    relative_humidity_percent=values.get(
                        WeatherParameter.RELATIVE_HUMIDITY_2M.value
                    ),
                    wind_speed_ms=values.get(WeatherParameter.WIND_SPEED_10M.value),
                    wind_direction_degrees=values.get(
                        WeatherParameter.WIND_DIRECTION_10M.value
                    ),
                    precipitation_mm_per_hour=values.get(
                        WeatherParameter.PRECIPITATION_CORRECTED.value
                    ),
                )
            )

        parameter_metadata = self._build_parameter_metadata(
            parameter_block=payload.get("parameters"),
            requested_parameters=requested_parameters,
        )
        connector_config = getattr(self.connector, "config", None)
        community = getattr(connector_config, "community", self.config.community)

        source = SourceMetadata(
            endpoint=response.request_url,
            api_name=self._mapping_get(header.get("api"), "name"),
            api_version=self._mapping_get(header.get("api"), "version"),
            community=community,
            requested_parameters=requested_parameters,
            request_parameters=response.request_params,
            parameter_metadata=parameter_metadata,
            data_sources=self._string_list(header.get("sources")),
            source_title=header.get("title"),
            time_standard="UTC",
            fill_value=fill_value,
            requested_period=request.date_range,
            returned_period=self._returned_period(header),
            api_geometry=self._api_geometry(payload.get("geometry")),
            api_messages=self._messages(payload.get("messages")),
            processing_latency=PROCESSING_LATENCY_NOTE,
            data_nature=DATA_NATURE_NOTE,
            attribution=ATTRIBUTION_NOTE,
        )

        retrieval = RetrievalMetadata(
            retrieved_at_utc=response.retrieved_at_utc,
            request_url=response.request_url,
            status_code=response.status_code,
        )

        return HourlyWeatherSeries(
            coordinates=request.coordinates,
            observations=observations,
            units=WeatherUnits(),
            source=source,
            retrieval=retrieval,
            data_classification=self._classify(
                requested_end=request.date_range.end,
                retrieved_at=response.retrieved_at_utc,
            ),
            observation_count=len(observations),
            missing_value_counts=missing_value_counts,
            latest_available_observation_at_utc=latest_available,
            raw_response=payload,
        )

    def _validate_supported_period(self, period: HistoricalDateRange) -> None:
        if period.start < MIN_HOURLY_DATE:
            raise InvalidDateRangeError(
                f"NASA POWER hourly data starts on {MIN_HOURLY_DATE.isoformat()}; "
                f"received start={period.start.isoformat()}"
            )

        today_utc = datetime.now(timezone.utc).date()
        if period.end > today_utc:
            raise InvalidDateRangeError(
                "NASA POWER does not provide future forecasts; "
                f"received end={period.end.isoformat()} after "
                f"{today_utc.isoformat()}"
            )

    def _classify(
        self,
        requested_end: date,
        retrieved_at: datetime,
    ) -> WeatherTemporalClassification:
        retrieved_date = retrieved_at.astimezone(timezone.utc).date()
        cutoff = retrieved_date - timedelta(days=self.config.recent_window_days)
        if requested_end >= cutoff:
            return WeatherTemporalClassification.MOST_RECENT_AVAILABLE
        return WeatherTemporalClassification.HISTORICAL

    @staticmethod
    def _coerce_fill_value(value: Any) -> float | None:
        if value is None:
            return None
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _coerce_value(
        raw_value: Any,
        fill_value: float | None,
    ) -> tuple[float | None, bool]:
        """Return (value, is_missing), preserving zero and nulling sentinels."""

        if raw_value is None:
            return None, True
        try:
            value = float(raw_value)
        except (TypeError, ValueError):
            return None, True

        if math.isnan(value) or math.isinf(value):
            return None, True
        if fill_value is not None and value == fill_value:
            return None, True
        return value, False

    @staticmethod
    def _collect_timestamps(
        parameter_block: Mapping[str, Any],
        requested_parameters: list[WeatherParameter],
    ) -> list[datetime]:
        keys: set[str] = set()
        for parameter in requested_parameters:
            values = parameter_block.get(parameter.value)
            if not isinstance(values, Mapping):
                raise InvalidNasaPowerResponseError(
                    f"Parameter block for {parameter.value} is not an object"
                )
            keys.update(str(key) for key in values.keys())

        timestamps = [
            NasaPowerWeatherService._parse_timestamp(key)
            for key in keys
        ]
        return sorted(set(timestamps))

    @staticmethod
    def _parse_timestamp(value: str) -> datetime:
        if len(value) != 10 or not value.isdigit():
            raise InvalidNasaPowerResponseError(
                f"Invalid NASA POWER hourly timestamp: {value!r}"
            )
        try:
            return datetime.strptime(value, "%Y%m%d%H").replace(
                tzinfo=timezone.utc
            )
        except ValueError as exc:
            raise InvalidNasaPowerResponseError(
                f"Invalid NASA POWER hourly timestamp: {value!r}"
            ) from exc

    def _build_parameter_metadata(
        self,
        parameter_block: Any,
        requested_parameters: list[WeatherParameter],
    ) -> dict[str, WeatherParameterMetadata]:
        if not isinstance(parameter_block, Mapping):
            raise InvalidNasaPowerResponseError(
                "NASA POWER response is missing parameters metadata"
            )

        metadata: dict[str, WeatherParameterMetadata] = {}
        for parameter in requested_parameters:
            api_metadata = parameter_block.get(parameter.value)
            if not isinstance(api_metadata, Mapping):
                raise InvalidNasaPowerResponseError(
                    f"Missing metadata for parameter {parameter.value}"
                )

            api_units = str(api_metadata.get("units", ""))
            definition = PARAMETER_DEFINITIONS[parameter.value]
            accepted_units = ACCEPTED_API_UNITS[parameter.value]
            normalized_units = accepted_units.get(api_units)
            if normalized_units is None:
                raise UnexpectedUnitsError(
                    parameter=parameter.value,
                    api_units=api_units,
                    expected_units=sorted(accepted_units.keys()),
                )

            metadata[parameter.value] = WeatherParameterMetadata(
                parameter=parameter,
                api_units=api_units,
                normalized_units=normalized_units,
                api_long_name=api_metadata.get("longname"),
                meaning=str(definition["meaning"]),
                measurement_height=definition["measurement_height"],
                meteorological_convention=definition[
                    "meteorological_convention"
                ],
            )
        return metadata

    @staticmethod
    def _mapping_get(value: Any, key: str) -> str | None:
        if isinstance(value, Mapping):
            item = value.get(key)
            return str(item) if item is not None else None
        return None

    @staticmethod
    def _string_list(value: Any) -> list[str]:
        if isinstance(value, list):
            return [str(item) for item in value]
        return []

    @staticmethod
    def _messages(value: Any) -> list[Any]:
        if isinstance(value, list):
            return value
        return []

    @staticmethod
    def _api_geometry(value: Any) -> ApiGeometry | None:
        if not isinstance(value, Mapping):
            return None
        coordinates = value.get("coordinates")
        if not isinstance(coordinates, (list, tuple)) or len(coordinates) < 2:
            return None
        try:
            raw = [float(item) for item in coordinates]
        except (TypeError, ValueError):
            return None

        return ApiGeometry(
            type=str(value.get("type", "Point")),
            longitude=raw[0],
            latitude=raw[1],
            site_elevation_m=raw[2] if len(raw) > 2 else None,
            raw_coordinates=raw,
        )

    @staticmethod
    def _returned_period(header: Mapping[str, Any]) -> HistoricalDateRange | None:
        start = NasaPowerWeatherService._parse_yyyymmdd(header.get("start"))
        end = NasaPowerWeatherService._parse_yyyymmdd(header.get("end"))
        if start is None or end is None:
            return None
        try:
            return HistoricalDateRange(start=start, end=end)
        except ValueError:
            return None

    @staticmethod
    def _parse_yyyymmdd(value: Any) -> date | None:
        if not isinstance(value, str):
            return None
        try:
            return datetime.strptime(value, "%Y%m%d").date()
        except ValueError:
            return None
