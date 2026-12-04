"""Normalization of raw NASA EONET events into the internal event model."""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any, Mapping

from .exceptions import InvalidEonetResponseError
from .geometry import validate_geometry
from .schemas import (
    EonetEvent,
    EonetEventsResponse,
    EonetGeometry,
    NormalizedEvent,
    NormalizedGeometryObservation,
    OriginalEventReference,
)
from .sync import stable_event_hash


def _parse_timestamp(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _coerce_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        numeric = float(value)
        return numeric if math.isfinite(numeric) else None
    if isinstance(value, str):
        try:
            numeric = float(value.strip())
        except ValueError:
            return None
        return numeric if math.isfinite(numeric) else None
    return None


def _event_status(raw_event: Mapping[str, Any], event: EonetEvent) -> str:
    if "closed" not in raw_event:
        return "unknown"
    if event.closed is None:
        return "open"
    if isinstance(event.closed, str) and event.closed.strip():
        return "closed"
    return "unknown"


def _normalize_geometry(
    geometry: EonetGeometry,
) -> NormalizedGeometryObservation:
    validation = validate_geometry(geometry.model_dump(mode="python"))
    return NormalizedGeometryObservation(
        date=geometry.date,
        type=geometry.type,
        coordinates=geometry.coordinates,
        magnitude_value=_coerce_float(geometry.magnitudeValue),
        magnitude_unit=geometry.magnitudeUnit,
        magnitude_description=geometry.magnitudeDescription,
        is_valid_geometry=validation.is_valid,
        validation_errors=list(validation.errors),
        validation_warnings=list(validation.warnings),
        additional_fields=dict(geometry.model_extra or {}),
    )


def normalize_event(
    raw_event: Mapping[str, Any],
    event: EonetEvent,
    *,
    raw_response_path: str | None,
    endpoint: str,
    retrieval_timestamp: datetime,
) -> NormalizedEvent:
    """Normalize one validated raw event while preserving source context."""

    geometry = [_normalize_geometry(item) for item in event.geometry]

    dated_observations: list[tuple[datetime, str]] = []
    for item in event.geometry:
        parsed = _parse_timestamp(item.date)
        if parsed is not None and item.date is not None:
            dated_observations.append((parsed, item.date))

    first_observation = (
        min(dated_observations, key=lambda pair: pair[0])[1]
        if dated_observations
        else None
    )
    last_observation = (
        max(dated_observations, key=lambda pair: pair[0])[1]
        if dated_observations
        else None
    )

    magnitude_value = _coerce_float(event.magnitudeValue)
    magnitude_unit = event.magnitudeUnit
    magnitude_description = event.magnitudeDescription
    magnitude_observation_date: str | None = None

    if magnitude_value is None:
        # EONET normally attaches magnitude to individual geometry entries.
        # Expose the latest non-null observation value at event level as a
        # convenience, while retaining every per-observation value above.
        for item in geometry:
            if item.magnitude_value is not None:
                magnitude_value = item.magnitude_value
                magnitude_unit = item.magnitude_unit
                magnitude_description = item.magnitude_description
                magnitude_observation_date = item.date

    return NormalizedEvent(
        event_id=event.id,
        title=event.title,
        description=event.description,
        link=event.link,
        categories=list(event.categories),
        status=_event_status(raw_event, event),  # type: ignore[arg-type]
        created_at=None,
        first_observation_at=first_observation,
        last_observation_at=last_observation,
        closed_at=event.closed,
        geometry=geometry,
        sources=list(event.sources),
        magnitude_value=magnitude_value,
        magnitude_unit=magnitude_unit,
        magnitude_description=magnitude_description,
        magnitude_observation_date=magnitude_observation_date,
        original_event_reference=OriginalEventReference(
            event_id=event.id,
            api_endpoint=endpoint,
            raw_response_path=raw_response_path,
            source_event_sha256=stable_event_hash(raw_event),
        ),
        retrieval_timestamp=retrieval_timestamp,
        additional_fields=dict(event.model_extra or {}),
    )


def normalize_events(
    payload: Mapping[str, Any],
    *,
    raw_response_path: str | None,
    endpoint: str,
    retrieval_timestamp: datetime,
) -> tuple[list[NormalizedEvent], list[str]]:
    """Normalize an event payload and de-duplicate event IDs.

    The first occurrence of a duplicate ID is retained; the duplicate IDs are
    reported so callers can surface the API inconsistency rather than silently
    creating duplicate records.
    """

    try:
        response = EonetEventsResponse.model_validate(payload)
    except ValueError as exc:
        raise InvalidEonetResponseError(
            f"NASA EONET event payload failed schema validation: {exc}"
        ) from exc

    raw_events = payload.get("events")
    if not isinstance(raw_events, list):
        raise InvalidEonetResponseError("NASA EONET payload is missing events")

    normalized: list[NormalizedEvent] = []
    duplicate_ids: list[str] = []
    seen: set[str] = set()

    for index, event in enumerate(response.events):
        if event.id in seen:
            duplicate_ids.append(event.id)
            continue
        seen.add(event.id)

        raw_event = raw_events[index] if index < len(raw_events) else {}
        if not isinstance(raw_event, Mapping):
            raise InvalidEonetResponseError(
                f"NASA EONET event at index {index} is not an object"
            )
        normalized.append(
            normalize_event(
                raw_event,
                event,
                raw_response_path=raw_response_path,
                endpoint=endpoint,
                retrieval_timestamp=retrieval_timestamp,
            )
        )

    return normalized, sorted(set(duplicate_ids))
