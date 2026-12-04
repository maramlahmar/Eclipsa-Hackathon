"""Asynchronous connector for the NASA POWER hourly point API.

The connector is deliberately thin: it performs the HTTP request, validates
the response envelope and returns the original JSON payload untouched.  The
service layer performs normalisation so callers that need the raw response can
still access it.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from typing import Any, Mapping

import httpx

from .exceptions import (
    InvalidDateRangeError,
    InvalidNasaPowerResponseError,
    NasaPowerConnectionError,
    NasaPowerHTTPError,
    NasaPowerTimeoutError,
)
from .schemas import (
    GeoCoordinates,
    HistoricalDateRange,
    NasaPowerApiResponse,
    WeatherParameter,
)
from .settings import MIN_HOURLY_DATE, NasaPowerConfig


class NasaPowerConnector:
    """Retrieve historical hourly data from NASA POWER.

    Parameters
    ----------
    config:
        Central API configuration.  Defaults to environment-based config.
    client:
        Optional injected ``httpx.AsyncClient``.  Useful for tests and for
        sharing a client across services.  The connector never closes an
        injected client.
    """

    def __init__(
        self,
        config: NasaPowerConfig | None = None,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.config = config or NasaPowerConfig.from_env()
        self._client = client

    def build_request_params(
        self,
        latitude: float,
        longitude: float,
        start: date,
        end: date,
    ) -> dict[str, str]:
        """Build the exact NASA POWER request parameters."""

        return {
            "parameters": ",".join(self.config.parameters),
            "community": self.config.community,
            "longitude": str(longitude),
            "latitude": str(latitude),
            "start": start.strftime("%Y%m%d"),
            "end": end.strftime("%Y%m%d"),
            "format": "JSON",
            "time-standard": "UTC",
        }

    async def fetch_hourly(
        self,
        latitude: float,
        longitude: float,
        start: date,
        end: date,
    ) -> NasaPowerApiResponse:
        """Fetch hourly historical weather for one point and date range.

        Raises
        ------
        NasaPowerTimeoutError
            The request timed out.
        NasaPowerConnectionError
            The endpoint could not be reached.
        NasaPowerHTTPError
            The API returned a non-200 status.
        InvalidNasaPowerResponseError
            The response was not valid NASA POWER JSON.
        InvalidDateRangeError
            The requested dates are invalid or predate hourly availability.
        """

        coordinates = GeoCoordinates(latitude=latitude, longitude=longitude)
        requested_period = HistoricalDateRange(start=start, end=end)

        if requested_period.start < MIN_HOURLY_DATE:
            raise InvalidDateRangeError(
                f"NASA POWER hourly data starts on {MIN_HOURLY_DATE.isoformat()}; "
                f"received start={requested_period.start.isoformat()}"
            )

        params = self.build_request_params(
            latitude=coordinates.latitude,
            longitude=coordinates.longitude,
            start=requested_period.start,
            end=requested_period.end,
        )
        timeout = httpx.Timeout(
            self.config.timeout_seconds,
            connect=self.config.connect_timeout_seconds,
        )

        try:
            if self._client is not None:
                response = await self._client.get(
                    self.config.hourly_endpoint,
                    params=params,
                    timeout=timeout,
                )
            else:
                async with httpx.AsyncClient(timeout=timeout) as client:
                    response = await client.get(
                        self.config.hourly_endpoint,
                        params=params,
                    )
        except httpx.TimeoutException as exc:
            raise NasaPowerTimeoutError(
                "NASA POWER request timed out after "
                f"{self.config.timeout_seconds:g} seconds"
            ) from exc
        except httpx.RequestError as exc:
            raise NasaPowerConnectionError(
                f"Could not reach NASA POWER at {self.config.hourly_endpoint}: {exc}"
            ) from exc

        if response.status_code != 200:
            raise NasaPowerHTTPError(
                status_code=response.status_code,
                message=response.reason_phrase,
                response_body=response.text,
            )

        raw_text = response.text
        try:
            payload = response.json()
        except (json.JSONDecodeError, ValueError) as exc:
            raise InvalidNasaPowerResponseError(
                "NASA POWER returned invalid JSON"
            ) from exc

        self._validate_payload_shape(payload)

        request_url = self._request_url(response, params)
        return NasaPowerApiResponse(
            request_url=request_url,
            status_code=response.status_code,
            retrieved_at_utc=datetime.now(timezone.utc),
            coordinates=coordinates,
            requested_period=requested_period,
            parameters=[
                WeatherParameter(parameter) for parameter in self.config.parameters
            ],
            request_params=params,
            payload=payload,
            raw_text=raw_text,
            response_headers=dict(response.headers),
        )

    @staticmethod
    def _validate_payload_shape(payload: Any) -> None:
        if not isinstance(payload, dict):
            raise InvalidNasaPowerResponseError(
                "NASA POWER response root must be a JSON object"
            )

        properties = payload.get("properties")
        if not isinstance(properties, Mapping):
            raise InvalidNasaPowerResponseError(
                "NASA POWER response is missing the 'properties' object"
            )
        if not isinstance(properties.get("parameter"), Mapping):
            raise InvalidNasaPowerResponseError(
                "NASA POWER response is missing properties.parameter"
            )

        header = payload.get("header")
        if not isinstance(header, Mapping):
            raise InvalidNasaPowerResponseError(
                "NASA POWER response is missing the 'header' object"
            )

        parameter_metadata = payload.get("parameters")
        if not isinstance(parameter_metadata, Mapping):
            raise InvalidNasaPowerResponseError(
                "NASA POWER response is missing the 'parameters' metadata object"
            )

    def _request_url(self, response: httpx.Response, params: dict[str, str]) -> str:
        request = getattr(response, "request", None)
        if request is not None and request.url is not None:
            return str(request.url)
        return str(
            httpx.URL(self.config.hourly_endpoint).copy_with(params=params)
        )
