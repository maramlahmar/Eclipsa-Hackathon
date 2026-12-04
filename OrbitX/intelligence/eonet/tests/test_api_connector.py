"""Tests for the asynchronous NASA EONET v3 connector."""

from __future__ import annotations

import asyncio
from datetime import date, datetime, timezone

import httpx
import pytest

from intelligence.eonet.api_connector import NasaEonetConnector
from intelligence.eonet.exceptions import (
    EonetConnectionError,
    EonetHTTPError,
    EonetTimeoutError,
    EonetValidationError,
    InvalidEonetDateRangeError,
    InvalidEonetResponseError,
)
from intelligence.eonet.geometry import ALGERIA_BBOX
from intelligence.eonet.settings import EonetConfig


FIXED_NOW = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)


def run(coroutine):
    return asyncio.run(coroutine)


def fetch_events_with_transport(handler, **kwargs):
    transport = httpx.MockTransport(handler)

    async def scenario():
        async with httpx.AsyncClient(transport=transport) as client:
            connector = NasaEonetConnector(client=client, clock=lambda: FIXED_NOW)
            return await connector.get_events(**kwargs)

    return run(scenario())


def fetch_categories_with_transport(handler):
    transport = httpx.MockTransport(handler)

    async def scenario():
        async with httpx.AsyncClient(transport=transport) as client:
            connector = NasaEonetConnector(client=client, clock=lambda: FIXED_NOW)
            return await connector.get_categories()

    return run(scenario())


def test_successful_event_response_preserves_payload(sample_events_payload):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/v3/events"
        assert request.url.params["category"] == "wildfires"
        assert request.url.params["status"] == "open"
        assert request.url.params["days"] == "7"
        assert request.url.params["start"] == "2026-11-01"
        assert request.url.params["end"] == "2026-12-01"
        assert request.url.params["limit"] == "5"
        assert request.url.params["bbox"] == "-8.7,37.1,12,18.9"
        return httpx.Response(200, json=sample_events_payload)

    result = fetch_events_with_transport(
        handler,
        category="wildfires",
        status="open",
        days=7,
        start=date(2026, 11, 1),
        end=date(2026, 12, 1),
        limit=5,
        bbox=ALGERIA_BBOX,
    )

    assert result.resource == "events"
    assert result.status_code == 200
    assert result.payload == sample_events_payload
    assert result.payload["events"][0]["id"] == "EONET_1"
    assert result.raw_text
    assert "EONET_1" in result.raw_text
    assert result.retrieved_at_utc == FIXED_NOW
    assert result.request_params["bbox"] == "-8.7,37.1,12,18.9"
    assert result.request_url.startswith("https://eonet.gsfc.nasa.gov/api/v3/events")


def test_categories_endpoint_returns_catalogue(sample_categories_payload):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/v3/categories"
        return httpx.Response(200, json=sample_categories_payload)

    result = fetch_categories_with_transport(handler)

    assert result.resource == "categories"
    assert result.payload == sample_categories_payload
    assert [item["id"] for item in result.payload["categories"]] == [
        "wildfires",
        "floods",
    ]


def test_empty_event_response_is_valid():
    payload = {"title": "EONET Events", "events": []}

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=payload)

    result = fetch_events_with_transport(handler, category="wildfires")

    assert result.payload["events"] == []


def test_invalid_json_raises_domain_error():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            text="<html>not json</html>",
            headers={"content-type": "application/json"},
        )

    with pytest.raises(InvalidEonetResponseError):
        fetch_events_with_transport(handler)


def test_http_error_raises_domain_error():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="service unavailable")

    with pytest.raises(EonetHTTPError) as exc_info:
        fetch_events_with_transport(handler)

    assert exc_info.value.status_code == 503
    assert "service unavailable" in str(exc_info.value)


def test_timeout_raises_domain_error():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    with pytest.raises(EonetTimeoutError):
        fetch_events_with_transport(handler)


def test_connection_error_raises_domain_error():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    with pytest.raises(EonetConnectionError):
        fetch_events_with_transport(handler)


def test_invalid_response_shape_raises_domain_error():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"title": "EONET Events"})

    with pytest.raises(InvalidEonetResponseError):
        fetch_events_with_transport(handler)


def test_build_events_params_is_configurable_and_validated():
    connector = NasaEonetConnector(
        config=EonetConfig(base_url="https://example.test/custom")
    )

    params = connector.build_events_params(
        category="wildfires",
        status="ALL",
        days=3,
        start=datetime(2026, 11, 1, 23, 30, tzinfo=timezone.utc),
        end="2026-11-04",
        limit=10,
        bbox=(-8.7, 37.1, 12.0, 18.9),
        source="IRWIN",
    )

    assert params == {
        "category": "wildfires",
        "source": "IRWIN",
        "status": "all",
        "days": "3",
        "start": "2026-11-01",
        "end": "2026-11-04",
        "bbox": "-8.7,37.1,12,18.9",
        "limit": "10",
    }
    assert connector.config.events_endpoint == "https://example.test/custom/events"


def test_invalid_status_is_rejected():
    connector = NasaEonetConnector()

    with pytest.raises(EonetValidationError):
        connector.build_events_params(status="active")


def test_invalid_bbox_is_rejected():
    connector = NasaEonetConnector()

    with pytest.raises(EonetValidationError):
        connector.build_events_params(bbox=(-200.0, 37.1, 12.0, 18.9))

    with pytest.raises(EonetValidationError):
        connector.build_events_params(bbox=(-8.7, 37.1, 12.0))


def test_reversed_date_range_is_rejected():
    connector = NasaEonetConnector()

    with pytest.raises(InvalidEonetDateRangeError):
        connector.build_events_params(start="2026-12-02", end="2026-12-01")
