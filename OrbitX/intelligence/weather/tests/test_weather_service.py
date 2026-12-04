"""Tests for the NASA POWER normalisation service and storage."""

from __future__ import annotations

import asyncio
import copy
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest
from pydantic import ValidationError

from intelligence.weather.exceptions import (
    InvalidDateRangeError,
    MissingWeatherParametersError,
    NoWeatherObservationsError,
    UnexpectedUnitsError,
)
from intelligence.weather.schemas import (
    GeoCoordinates,
    HistoricalDateRange,
    HourlyWeatherSeries,
    NasaPowerApiResponse,
    WeatherParameter,
    WeatherTemporalClassification,
)
from intelligence.weather.service import NasaPowerWeatherService
from intelligence.weather.settings import NasaPowerConfig
from intelligence.weather.storage import NasaPowerWeatherStore

RETRIEVED_AT = datetime(2024, 1, 5, 12, 0, tzinfo=timezone.utc)


def run(coroutine):
    return asyncio.run(coroutine)


class FakeConnector:
    """Deterministic connector that never performs network I/O."""

    def __init__(
        self,
        payload: dict,
        retrieved_at: datetime = RETRIEVED_AT,
        parameters: list[WeatherParameter] | None = None,
    ) -> None:
        self.payload = payload
        self.retrieved_at = retrieved_at
        self.parameters = parameters or [
            WeatherParameter.TEMPERATURE_2M,
            WeatherParameter.RELATIVE_HUMIDITY_2M,
            WeatherParameter.WIND_SPEED_10M,
            WeatherParameter.WIND_DIRECTION_10M,
            WeatherParameter.PRECIPITATION_CORRECTED,
        ]

    async def fetch_hourly(self, latitude, longitude, start, end):
        coordinates = GeoCoordinates(latitude=latitude, longitude=longitude)
        period = HistoricalDateRange(start=start, end=end)
        raw_text = json.dumps(self.payload)
        return NasaPowerApiResponse(
            request_url=(
                "https://power.larc.nasa.gov/api/temporal/hourly/point?"
                f"latitude={latitude}&longitude={longitude}"
            ),
            status_code=200,
            retrieved_at_utc=self.retrieved_at,
            coordinates=coordinates,
            requested_period=period,
            parameters=self.parameters,
            request_params={
                "parameters": ",".join(p.value for p in self.parameters),
                "community": "RE",
                "longitude": str(longitude),
                "latitude": str(latitude),
                "start": start.strftime("%Y%m%d"),
                "end": end.strftime("%Y%m%d"),
                "format": "JSON",
                "time-standard": "UTC",
            },
            payload=self.payload,
            raw_text=raw_text,
            response_headers={"content-type": "application/json"},
        )


def make_service(payload, tmp_path, retrieved_at=RETRIEVED_AT):
    config = NasaPowerConfig(data_root=tmp_path)
    return NasaPowerWeatherService(
        config=config,
        connector=FakeConnector(payload, retrieved_at=retrieved_at),
        store=NasaPowerWeatherStore(tmp_path),
    )


def get_series(service, start=date(2024, 1, 1), end=date(2024, 1, 1)):
    return run(
        service.get_hourly_weather(
            latitude=36.720566,
            longitude=3.029026,
            start=start,
            end=end,
        )
    )


def test_successful_normalisation_and_units(sample_payload, tmp_path):
    series = get_series(make_service(sample_payload, tmp_path))

    assert isinstance(series, HourlyWeatherSeries)
    assert series.observation_count == 3
    assert len(series.observations) == 3

    first = series.observations[0]
    assert first.timestamp_utc == datetime(2024, 1, 1, 0, tzinfo=timezone.utc)
    assert first.temperature_c == 8.86
    assert first.relative_humidity_percent == 81.22
    assert first.wind_speed_ms == 3.22
    assert first.wind_direction_degrees == 203.8
    assert first.precipitation_mm_per_hour == 0.0

    assert series.units.temperature == "°C"
    assert series.units.relative_humidity == "%"
    assert series.units.wind_speed == "m/s"
    assert "FROM" in series.units.wind_direction
    assert series.units.precipitation == "mm/hour"

    assert series.source.source == "NASA_POWER"
    assert series.source.provider_name == "NASA POWER"
    assert series.source.api_name == "POWER Hourly API"
    assert series.source.api_version == "v2.10.5"
    assert series.source.data_sources == ["MERRA2", "POWER"]
    assert series.source.fill_value == -999.0
    assert series.source.time_standard == "UTC"
    assert series.source.requested_parameters == [
        WeatherParameter.TEMPERATURE_2M,
        WeatherParameter.RELATIVE_HUMIDITY_2M,
        WeatherParameter.WIND_SPEED_10M,
        WeatherParameter.WIND_DIRECTION_10M,
        WeatherParameter.PRECIPITATION_CORRECTED,
    ]
    assert series.source.request_parameters["community"] == "RE"
    assert series.source.request_parameters["time-standard"] == "UTC"
    assert series.source.request_parameters["parameters"] == (
        "T2M,RH2M,WS10M,WD10M,PRECTOTCORR"
    )
    assert series.source.parameter_metadata["T2M"].api_units == "C"
    assert series.source.parameter_metadata["T2M"].normalized_units == "°C"
    assert "comes FROM" in (
        series.source.parameter_metadata["WD10M"].meteorological_convention or ""
    )
    assert series.source.api_geometry is not None
    assert series.source.api_geometry.longitude == 3.029
    assert series.source.api_geometry.site_elevation_m == 415.58
    assert series.source.returned_period == HistoricalDateRange(
        start=date(2024, 1, 1), end=date(2024, 1, 1)
    )

    assert series.retrieval.retrieved_at_utc == RETRIEVED_AT
    assert series.retrieval.status_code == 200
    assert series.data_classification == WeatherTemporalClassification.HISTORICAL
    assert series.is_forecast is False
    assert series.future_forecast_supported is False
    assert "NOT provided" in series.forecast_limitation
    assert "2-3 day" in series.source.processing_latency
    assert series.raw_response == sample_payload


def test_normalisation_preserves_null_and_zero_values(sample_payload, tmp_path):
    payload = copy.deepcopy(sample_payload)
    parameters = payload["properties"]["parameter"]
    parameters["T2M"]["2024010101"] = -999.0
    del parameters["RH2M"]["2024010102"]
    parameters["WS10M"]["2024010102"] = None
    parameters["WD10M"]["2024010100"] = 0.0
    parameters["PRECTOTCORR"]["2024010101"] = 0.0

    series = get_series(make_service(payload, tmp_path))

    assert series.observations[0].wind_direction_degrees == 0.0
    assert series.observations[1].temperature_c is None
    assert series.observations[1].precipitation_mm_per_hour == 0.0
    assert series.observations[2].relative_humidity_percent is None
    assert series.observations[2].wind_speed_ms is None

    assert series.missing_value_counts["T2M"] == 1
    assert series.missing_value_counts["RH2M"] == 1
    assert series.missing_value_counts["WS10M"] == 1
    assert series.missing_value_counts["WD10M"] == 0
    assert series.missing_value_counts["PRECTOTCORR"] == 0
    assert series.latest_available_observation_at_utc == datetime(
        2024, 1, 1, 2, tzinfo=timezone.utc
    )


def test_raw_and_processed_data_are_stored_separately(sample_payload, tmp_path):
    series = get_series(make_service(sample_payload, tmp_path))

    assert series.raw_response_reference is not None
    assert series.processed_output_reference is not None

    raw_path = tmp_path / series.raw_response_reference.path
    processed_path = tmp_path / series.processed_output_reference.path

    assert raw_path.exists()
    assert processed_path.exists()
    assert Path(series.raw_response_reference.path).parent.as_posix().startswith(
        "01_RAW_DATA/04_WEATHER/NASA_POWER/HOURLY"
    )
    assert Path(series.processed_output_reference.path).parent.as_posix().startswith(
        "02_PROCESSED_DATA/WEATHER/HISTORICAL"
    )
    assert "20240101" in raw_path.name
    assert "lat36.720566N" in raw_path.name
    assert "lon3.029026E" in raw_path.name

    stored_raw = json.loads(raw_path.read_text(encoding="utf-8"))
    assert stored_raw == sample_payload

    stored_processed = json.loads(processed_path.read_text(encoding="utf-8"))
    assert "raw_response" not in stored_processed
    assert stored_processed["raw_response_reference"]["path"] == (
        series.raw_response_reference.path
    )
    assert stored_processed["source"]["source"] == "NASA_POWER"
    assert stored_processed["retrieval"]["retrieved_at_utc"] == (
        RETRIEVED_AT.isoformat().replace("+00:00", "Z")
    )
    assert stored_processed["observations"][0]["temperature_c"] == 8.86


def test_identical_raw_responses_are_not_stored_twice(sample_payload, tmp_path):
    service = make_service(sample_payload, tmp_path)

    first = get_series(service)
    second = get_series(service)

    assert first.raw_response_reference is not None
    assert second.raw_response_reference is not None
    assert first.raw_response_reference.path == second.raw_response_reference.path

    raw_files = list((tmp_path / "01_RAW_DATA").rglob("*.json"))
    processed_files = list((tmp_path / "02_PROCESSED_DATA").rglob("*.json"))
    assert len(raw_files) == 1
    assert len(processed_files) == 1


def test_identical_raw_content_is_deduped_across_retrieval_times(sample_payload, tmp_path):
    first = get_series(
        make_service(
            sample_payload,
            tmp_path,
            retrieved_at=datetime(2024, 1, 5, 12, 0, tzinfo=timezone.utc),
        )
    )
    second = get_series(
        make_service(
            sample_payload,
            tmp_path,
            retrieved_at=datetime(2024, 1, 6, 12, 0, tzinfo=timezone.utc),
        )
    )

    assert first.raw_response_reference is not None
    assert second.raw_response_reference is not None
    assert first.raw_response_reference.path == second.raw_response_reference.path
    assert len(list((tmp_path / "01_RAW_DATA").rglob("*.json"))) == 1


def test_raw_dedupe_ignores_volatile_processing_times(sample_payload, tmp_path):
    first_payload = copy.deepcopy(sample_payload)
    second_payload = copy.deepcopy(sample_payload)
    first_payload["times"] = {"data": 0.617, "process": 0.02}
    second_payload["times"] = {"data": 1.204, "process": 0.31}

    first = get_series(make_service(first_payload, tmp_path))
    second = get_series(make_service(second_payload, tmp_path))

    assert first.raw_response_reference is not None
    assert second.raw_response_reference is not None
    assert first.raw_response_reference.path == second.raw_response_reference.path
    assert first.raw_response_reference.sha256 == second.raw_response_reference.sha256
    assert len(list((tmp_path / "01_RAW_DATA").rglob("*.json"))) == 1


def test_recent_data_is_classified_as_most_recent_available(sample_payload, tmp_path):
    retrieved_at = datetime(2024, 1, 3, 12, 0, tzinfo=timezone.utc)
    service = make_service(sample_payload, tmp_path, retrieved_at=retrieved_at)

    series = get_series(service, start=date(2024, 1, 1), end=date(2024, 1, 2))

    assert series.data_classification == (
        WeatherTemporalClassification.MOST_RECENT_AVAILABLE
    )
    assert series.is_forecast is False


def test_missing_weather_parameter_raises(sample_payload, tmp_path):
    del sample_payload["properties"]["parameter"]["RH2M"]
    service = make_service(sample_payload, tmp_path)

    with pytest.raises(MissingWeatherParametersError) as exc_info:
        get_series(service)

    assert exc_info.value.missing_parameters == ["RH2M"]


def test_unexpected_api_units_raise(sample_payload, tmp_path):
    sample_payload["parameters"]["T2M"]["units"] = "K"
    service = make_service(sample_payload, tmp_path)

    with pytest.raises(UnexpectedUnitsError):
        get_series(service)


def test_empty_observations_raise(sample_payload, tmp_path):
    for values in sample_payload["properties"]["parameter"].values():
        values.clear()
    service = make_service(sample_payload, tmp_path)

    with pytest.raises(NoWeatherObservationsError):
        get_series(service)


@pytest.mark.parametrize(
    "latitude, longitude",
    [
        (91.0, 3.029026),
        (-90.0001, 3.029026),
        (36.720566, 180.1),
        (36.720566, -180.1),
    ],
)
def test_invalid_coordinates_are_rejected(latitude, longitude, sample_payload, tmp_path):
    service = make_service(sample_payload, tmp_path)

    with pytest.raises(ValidationError):
        run(
            service.get_hourly_weather(
                latitude=latitude,
                longitude=longitude,
                start=date(2024, 1, 1),
                end=date(2024, 1, 1),
            )
        )


def test_reversed_date_range_is_rejected(sample_payload, tmp_path):
    service = make_service(sample_payload, tmp_path)

    with pytest.raises(ValidationError):
        run(
            service.get_hourly_weather(
                latitude=36.720566,
                longitude=3.029026,
                start=date(2024, 1, 2),
                end=date(2024, 1, 1),
            )
        )


def test_date_before_nasa_power_hourly_coverage_is_rejected(sample_payload, tmp_path):
    service = make_service(sample_payload, tmp_path)

    with pytest.raises(InvalidDateRangeError):
        run(
            service.get_hourly_weather(
                latitude=36.720566,
                longitude=3.029026,
                start=date(2000, 12, 31),
                end=date(2001, 1, 1),
            )
        )


def test_future_date_range_is_rejected(sample_payload, tmp_path):
    service = make_service(sample_payload, tmp_path)
    tomorrow = datetime.now(timezone.utc).date() + timedelta(days=1)

    with pytest.raises(InvalidDateRangeError):
        run(
            service.get_hourly_weather(
                latitude=36.720566,
                longitude=3.029026,
                start=tomorrow,
                end=tomorrow,
            )
        )
