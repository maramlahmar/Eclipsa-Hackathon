"""Shared fixtures and deterministic fakes for NASA EONET tests."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

import httpx
import pytest

from intelligence.eonet.api_connector import NasaEonetConnector
from intelligence.eonet.schemas import EonetApiResponse
from intelligence.eonet.settings import EonetConfig

RETRIEVED_AT = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)


@pytest.fixture
def sample_events_payload() -> dict[str, Any]:
    return {
        "title": "EONET Events",
        "description": "Natural events from EONET.",
        "link": "https://eonet.gsfc.nasa.gov/api/v3/events",
        "events": [
            {
                "id": "EONET_1",
                "title": "Wildfire Test, Algeria",
                "description": "Synthetic test wildfire",
                "link": "https://eonet.gsfc.nasa.gov/api/v3/events/EONET_1",
                "closed": None,
                "categories": [{"id": "wildfires", "title": "Wildfires"}],
                "sources": [
                    {
                        "id": "IRWIN",
                        "url": "https://example.test/incidents/EONET_1",
                    }
                ],
                "geometry": [
                    {
                        "magnitudeValue": 100.0,
                        "magnitudeUnit": "acres",
                        "magnitudeDescription": "reported area",
                        "date": "2026-11-30T10:00:00Z",
                        "type": "Point",
                        "coordinates": [3.0, 36.7],
                    }
                ],
            },
            {
                "id": "EONET_2",
                "title": "Flood Test, outside Algeria",
                "description": None,
                "link": "https://eonet.gsfc.nasa.gov/api/v3/events/EONET_2",
                "closed": "2026-11-29T00:00:00Z",
                "categories": [
                    {"id": "floods", "title": "Floods"},
                    {"id": "severeStorms", "title": "Severe Storms"},
                ],
                "sources": [{"id": "GDACS", "url": "https://example.test/flood"}],
                "geometry": [
                    {
                        "magnitudeValue": 500.0,
                        "magnitudeUnit": "hectare",
                        "date": "2026-11-28T00:00:00Z",
                        "type": "Polygon",
                        "coordinates": [
                            [
                                [100.0, 0.0],
                                [101.0, 0.0],
                                [101.0, 1.0],
                                [100.0, 1.0],
                                [100.0, 0.0],
                            ]
                        ],
                    }
                ],
            },
        ],
    }


@pytest.fixture
def sample_categories_payload() -> dict[str, Any]:
    return {
        "title": "EONET Event Categories",
        "description": "List of all the available event categories in the EONET system",
        "link": "https://eonet.gsfc.nasa.gov/api/v3/categories",
        "categories": [
            {
                "id": "wildfires",
                "title": "Wildfires",
                "link": "https://eonet.gsfc.nasa.gov/api/v3/categories/wildfires",
                "layers": "https://eonet.gsfc.nasa.gov/api/v3/layers/wildfires",
            },
            {
                "id": "floods",
                "title": "Floods",
                "link": "https://eonet.gsfc.nasa.gov/api/v3/categories/floods",
                "layers": "https://eonet.gsfc.nasa.gov/api/v3/layers/floods",
            },
        ],
    }


def make_api_response(
    resource: str,
    payload: dict[str, Any],
    *,
    params: dict[str, str] | None = None,
    retrieved_at: datetime = RETRIEVED_AT,
) -> EonetApiResponse:
    endpoint = (
        "https://example.test/api/v3/events"
        if resource == "events"
        else "https://example.test/api/v3/categories"
    )
    request_url = str(httpx.URL(endpoint).copy_with(params=params or {}))
    return EonetApiResponse(
        resource=resource,  # type: ignore[arg-type]
        endpoint=endpoint,
        request_url=request_url,
        status_code=200,
        retrieved_at_utc=retrieved_at,
        request_params=params or {},
        payload=payload,
        raw_text=json.dumps(payload, ensure_ascii=False),
        response_headers={"content-type": "application/json"},
    )


class FakeConnector:
    """Deterministic connector that never performs network I/O."""

    def __init__(
        self,
        events_payload: dict[str, Any] | None = None,
        categories_payload: dict[str, Any] | None = None,
        *,
        retrieved_at: datetime = RETRIEVED_AT,
    ) -> None:
        self.events_payload = events_payload
        self.categories_payload = categories_payload
        self.retrieved_at = retrieved_at
        self.calls: list[dict[str, Any]] = []
        self._config = EonetConfig(base_url="https://example.test/api/v3")

    async def get_events(self, **kwargs: Any) -> EonetApiResponse:
        self.calls.append(kwargs)
        params = NasaEonetConnector(config=self._config).build_events_params(**kwargs)
        if self.events_payload is None:
            raise AssertionError("FakeConnector has no events payload")
        return make_api_response(
            "events",
            self.events_payload,
            params=params,
            retrieved_at=self.retrieved_at,
        )

    async def get_categories(self) -> EonetApiResponse:
        if self.categories_payload is None:
            raise AssertionError("FakeConnector has no categories payload")
        return make_api_response(
            "categories",
            self.categories_payload,
            retrieved_at=self.retrieved_at,
        )
