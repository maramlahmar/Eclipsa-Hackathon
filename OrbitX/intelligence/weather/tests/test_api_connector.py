"""Tests for the asynchronous NASA POWER connector."""

from __future__ import annotations

import asyncio
from datetime import date

import httpx
import pytest

from intelligence.weather.api_connector import NasaPowerConnector
from intelligence.weather.exceptions import (
    InvalidDateRangeError,
    InvalidNasaPowerResponseError,
    NasaPowerConnectionError,
    NasaPowerHTTPError,
    NasaPowerTimeoutError,
)
from intelligence.weather.settings import NasaPowerConfig


def run(coroutine):
    return asyncio.run(coroutine)


def fetch_with_transport(handler, latitude=36.720566, longitude=3.029026):
    transport = httpx.MockTransport(handler)

    async def scenario():
        async with httpx.AsyncClient(transport=transport) as client:
            connector = NasaPowerConnector(client=client)
            return await connector.fetch_hourly(
                latitude=latitude,
                longitude=longitude,
                start=date(2024, 1, 1),
                end=date(2024, 1, 1),
            )

    return run(scenario())


def test_successful_response_preserves_original_payload(sample_payload):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["parameters"] == (
            "T2M,RH2M,WS10M,WD10M,PRECTOTCORR"
        )
        assert request.url.params["community"] == "RE"
        assert request.url.params["longitude"] == "3.029026"
        assert request.url.params["latitude"] == "36.720566"
        assert request.url.params["start"] == "20240101"
        assert request.url.params["end"] == "20240101"
        assert request.url.params["format"] == "JSON"
        assert request.url.params["time-standard"] == "UTC"
        return httpx.Response(200, json=sample_payload)

    result = fetch_with_transport(handler)

    assert result.status_code == 200
    assert result.payload == sample_payload
    assert result.payload["header"]["api"]["version"] == "v2.10.5"
    assert result.payload["header"]["sources"] == ["MERRA2", "POWER"]
    assert result.payload["header"]["fill_value"] == -999.0
    assert result.raw_text
    assert "T2M" in result.raw_text
    assert result.retrieved_at_utc.tzinfo is not None
    assert result.request_url.startswith(NasaPowerConfig().hourly_endpoint)
    assert result.parameters[0].value == "T2M"
    assert result.request_params["parameters"] == "T2M,RH2M,WS10M,WD10M,PRECTOTCORR"
    assert result.request_params["time-standard"] == "UTC"


def test_build_request_params_are_configurable():
    config = NasaPowerConfig(
        base_url="https://example.test",
        hourly_path="/custom/hourly",
        community="AG",
        parameters=("T2M",),
    )
    connector = NasaPowerConnector(config=config)

    params = connector.build_request_params(
        latitude=10.5,
        longitude=-20.25,
        start=date(2020, 2, 3),
        end=date(2020, 2, 4),
    )

    assert params == {
        "parameters": "T2M",
        "community": "AG",
        "longitude": "-20.25",
        "latitude": "10.5",
        "start": "20200203",
        "end": "20200204",
        "format": "JSON",
        "time-standard": "UTC",
    }
    assert config.hourly_endpoint == "https://example.test/custom/hourly"


def test_timeout_raises_domain_error():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    with pytest.raises(NasaPowerTimeoutError):
        fetch_with_transport(handler)


def test_connection_error_raises_domain_error():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    with pytest.raises(NasaPowerConnectionError):
        fetch_with_transport(handler)


def test_http_error_raises_domain_error():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="service unavailable")

    with pytest.raises(NasaPowerHTTPError) as exc_info:
        fetch_with_transport(handler)

    assert exc_info.value.status_code == 503
    assert "service unavailable" in str(exc_info.value)


def test_invalid_json_raises_domain_error():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            text="<html>not json</html>",
            headers={"content-type": "application/json"},
        )

    with pytest.raises(InvalidNasaPowerResponseError):
        fetch_with_transport(handler)


def test_invalid_response_shape_raises_domain_error(sample_payload):
    del sample_payload["properties"]["parameter"]

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=sample_payload)

    with pytest.raises(InvalidNasaPowerResponseError):
        fetch_with_transport(handler)


def test_dates_before_hourly_availability_are_rejected():
    connector = NasaPowerConnector()

    async def scenario():
        return await connector.fetch_hourly(
            latitude=36.720566,
            longitude=3.029026,
            start=date(1999, 1, 1),
            end=date(1999, 1, 2),
        )

    with pytest.raises(InvalidDateRangeError):
        run(scenario())
