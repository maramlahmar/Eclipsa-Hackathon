"""Asynchronous connector for the official NASA EONET v3 API.

The connector is intentionally thin: it performs the HTTP request, validates
the response envelope and returns the original JSON payload untouched.  The
service layer performs normalization and persistence.  No API key is required.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any, Callable, Mapping, Sequence

import httpx

from .exceptions import (
    EonetConnectionError,
    EonetHTTPError,
    EonetTimeoutError,
    EonetValidationError,
    InvalidEonetDateRangeError,
    InvalidEonetResponseError,
)
from .geometry import BoundingBox
from .schemas import EonetApiResponse
from .settings import EonetConfig


_VALID_STATUSES = {"open", "closed", "all"}


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _normalise_date_parameter(value: date | datetime | str | None, name: str) -> str | None:
    if value is None:
        return None

    if isinstance(value, datetime):
        if value.tzinfo is not None:
            value = value.astimezone(timezone.utc)
        return value.date().isoformat()

    if isinstance(value, date):
        return value.isoformat()

    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            if "T" in text or " " in text:
                parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
                if parsed.tzinfo is not None:
                    parsed = parsed.astimezone(timezone.utc)
                return parsed.date().isoformat()
            return date.fromisoformat(text).isoformat()
        except ValueError as exc:
            raise EonetValidationError(
                f"{name} must be an ISO date (YYYY-MM-DD) or datetime; "
                f"received {value!r}"
            ) from exc

    raise EonetValidationError(
        f"{name} must be a date, datetime or ISO date string; "
        f"received {type(value).__name__}"
    )


def _positive_int(value: int | None, name: str) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise EonetValidationError(f"{name} must be a positive integer")
    return value


class NasaEonetConnector:
    """Retrieve events and categories from NASA EONET v3.

    Parameters
    ----------
    config:
        Central API configuration. Defaults to environment-based config.
    client:
        Optional injected ``httpx.AsyncClient``. Useful for tests and for
        sharing a client across services. The connector never closes an
        injected client.
    clock:
        Optional UTC clock injection for deterministic tests/metadata.
    """

    def __init__(
        self,
        config: EonetConfig | None = None,
        client: httpx.AsyncClient | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.config = config or EonetConfig.from_env()
        self._client = client
        self._clock = clock or _utc_now

    def build_events_params(
        self,
        *,
        category: str | None = None,
        status: str | None = None,
        days: int | None = None,
        start: date | datetime | str | None = None,
        end: date | datetime | str | None = None,
        limit: int | None = None,
        bbox: BoundingBox | Sequence[float] | str | None = None,
        source: str | None = None,
    ) -> dict[str, str]:
        """Build and validate EONET ``GET /events`` query parameters."""

        params: dict[str, str] = {}

        if category is not None:
            if not isinstance(category, str) or not category.strip():
                raise EonetValidationError("category must be a non-empty string")
            params["category"] = category.strip()

        if source is not None:
            if not isinstance(source, str) or not source.strip():
                raise EonetValidationError("source must be a non-empty string")
            params["source"] = source.strip()

        if status is not None:
            if not isinstance(status, str):
                raise EonetValidationError("status must be 'open', 'closed' or 'all'")
            normalised_status = status.strip().lower()
            if normalised_status not in _VALID_STATUSES:
                raise EonetValidationError(
                    "status must be 'open', 'closed' or 'all'; "
                    f"received {status!r}"
                )
            params["status"] = normalised_status

        days_value = _positive_int(days, "days")
        if days_value is not None:
            params["days"] = str(days_value)

        start_value = _normalise_date_parameter(start, "start")
        end_value = _normalise_date_parameter(end, "end")
        if start_value is not None and end_value is not None:
            if date.fromisoformat(end_value) < date.fromisoformat(start_value):
                raise InvalidEonetDateRangeError(
                    "end date must be on or after start date"
                )
        if start_value is not None:
            params["start"] = start_value
        if end_value is not None:
            params["end"] = end_value

        if bbox is not None:
            try:
                bbox_value = BoundingBox.from_value(bbox)
            except (TypeError, ValueError) as exc:
                raise EonetValidationError(f"invalid bbox: {exc}") from exc
            params["bbox"] = bbox_value.to_api_value()

        limit_value = _positive_int(limit, "limit")
        if limit_value is not None:
            params["limit"] = str(limit_value)

        return params

    async def get_events(
        self,
        *,
        category: str | None = None,
        status: str | None = None,
        days: int | None = None,
        start: date | datetime | str | None = None,
        end: date | datetime | str | None = None,
        limit: int | None = None,
        bbox: BoundingBox | Sequence[float] | str | None = None,
        source: str | None = None,
    ) -> EonetApiResponse:
        """Retrieve events from ``GET /events`` with caller-selected filters.

        The EONET bbox order is ``min_lon,max_lat,max_lon,min_lat``.  Pass a
        :class:`~intelligence.eonet.geometry.BoundingBox` to avoid ambiguity, or
        pass a four-value sequence/string already in EONET order.
        """

        params = self.build_events_params(
            category=category,
            status=status,
            days=days,
            start=start,
            end=end,
            limit=limit,
            bbox=bbox,
            source=source,
        )
        return await self._request("events", self.config.events_endpoint, params)

    async def get_categories(self) -> EonetApiResponse:
        """Retrieve the current EONET category catalogue.

        Callers should use this endpoint to verify available categories rather
        than assuming that a hard-coded catalogue is complete.
        """

        return await self._request(
            "categories",
            self.config.categories_endpoint,
            {},
        )

    # ``fetch_*`` aliases read naturally in service code and scripts.
    async def fetch_events(self, **kwargs: Any) -> EonetApiResponse:
        return await self.get_events(**kwargs)

    async def fetch_categories(self) -> EonetApiResponse:
        return await self.get_categories()

    async def _request(
        self,
        resource: str,
        endpoint: str,
        params: dict[str, str],
    ) -> EonetApiResponse:
        timeout = httpx.Timeout(
            self.config.timeout_seconds,
            connect=self.config.connect_timeout_seconds,
        )
        headers = {"User-Agent": self.config.user_agent, "Accept": "application/json"}

        try:
            if self._client is not None:
                response = await self._client.get(
                    endpoint,
                    params=params or None,
                    timeout=timeout,
                    headers=headers,
                )
            else:
                async with httpx.AsyncClient(timeout=timeout) as client:
                    response = await client.get(
                        endpoint,
                        params=params or None,
                        headers=headers,
                    )
        except httpx.TimeoutException as exc:
            raise EonetTimeoutError(
                f"NASA EONET request timed out after "
                f"{self.config.timeout_seconds:g} seconds"
            ) from exc
        except httpx.RequestError as exc:
            raise EonetConnectionError(
                f"Could not reach NASA EONET at {endpoint}: {exc}"
            ) from exc

        if response.status_code < 200 or response.status_code >= 300:
            raise EonetHTTPError(
                status_code=response.status_code,
                message=response.reason_phrase,
                response_body=response.text,
            )

        raw_text = response.text
        try:
            payload = response.json()
        except (ValueError, TypeError) as exc:
            raise InvalidEonetResponseError(
                "NASA EONET returned invalid JSON"
            ) from exc

        self._validate_payload_shape(payload, resource)

        request = getattr(response, "request", None)
        request_url = (
            str(request.url)
            if request is not None and request.url is not None
            else endpoint
        )

        return EonetApiResponse(
            resource=resource,  # type: ignore[arg-type]
            endpoint=endpoint,
            request_url=request_url,
            status_code=response.status_code,
            retrieved_at_utc=self._clock(),
            request_params=params,
            payload=payload,
            raw_text=raw_text,
            response_headers=dict(response.headers),
        )

    @staticmethod
    def _validate_payload_shape(payload: Any, resource: str) -> None:
        if not isinstance(payload, Mapping):
            raise InvalidEonetResponseError(
                "NASA EONET response root must be a JSON object"
            )

        expected_key = "events" if resource == "events" else "categories"
        if not isinstance(payload.get(expected_key), list):
            raise InvalidEonetResponseError(
                f"NASA EONET response is missing the '{expected_key}' list"
            )
