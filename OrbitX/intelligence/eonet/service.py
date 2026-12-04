"""Reusable NASA EONET v3 retrieval and normalization service.

The service supports open/closed wildfires, arbitrary event filters, date
ranges, the Algeria bounding box and the category catalogue.  It intentionally
does not merge EONET events with FIRMS detections and does not start a
background polling loop.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any, Sequence

from .api_connector import NasaEonetConnector
from .exceptions import InvalidEonetResponseError
from .geometry import (
    ALGERIA_BBOX,
    BoundingBox,
    geometry_intersects_bbox,
)
from .normalizer import normalize_events
from .schemas import (
    EonetCategoriesResponse,
    EonetCategoriesResult,
    EonetRetrievalResult,
    NormalizedEvent,
    NormalizedEventCollection,
)
from .settings import (
    BOUNDARY_NOTE,
    CATALOGUE_NATURE_NOTE,
    GEOMETRY_NOTE,
    OPEN_EVENT_NOTE,
    EonetConfig,
)
from .storage import EonetStore
from .sync import load_sync_state, update_sync_state


class EonetService:
    """Retrieve, normalize, persist and synchronize NASA EONET events."""

    def __init__(
        self,
        config: EonetConfig | None = None,
        connector: NasaEonetConnector | None = None,
        store: EonetStore | None = None,
    ) -> None:
        self.config = config or EonetConfig.from_env()
        self.connector = connector or NasaEonetConnector(config=self.config)
        self.store = store or EonetStore(data_root=self.config.data_root)

    # ------------------------------------------------------------------
    # Event retrieval
    # ------------------------------------------------------------------

    async def fetch_events(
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
    ) -> EonetRetrievalResult:
        """Retrieve, persist, normalize and synchronize EONET events.

        If ``bbox`` is supplied, it is sent to the API and then applied again
        locally to each event's geometry.  The API and local counts are recorded
        separately.  The bounding-box pass is not exact national-boundary
        filtering.
        """

        bbox_model = self._coerce_bbox(bbox)
        geometry_filter = self._geometry_filter_name(bbox_model)

        response = await self.connector.get_events(
            category=category,
            status=status,
            days=days,
            start=start,
            end=end,
            limit=limit,
            bbox=bbox_model,
            source=source,
        )

        raw_reference = self.store.save_raw_response(response)

        normalized, duplicate_ids = normalize_events(
            response.payload,
            raw_response_path=raw_reference.path,
            endpoint=response.request_url,
            retrieval_timestamp=response.retrieved_at_utc,
        )

        raw_events = response.payload.get("events")
        api_event_count = len(raw_events) if isinstance(raw_events, list) else 0
        original_event_ids = (
            [
                event["id"]
                for event in raw_events
                if isinstance(event, dict) and isinstance(event.get("id"), str)
            ]
            if isinstance(raw_events, list)
            else []
        )
        unique_event_count = len(normalized)

        if bbox_model is not None:
            local_events = [
                event
                for event in normalized
                if self._normalized_event_intersects_bbox(event, bbox_model)
            ]
            local_filtered_out_count = unique_event_count - len(local_events)
        else:
            local_events = normalized
            local_filtered_out_count = 0

        collection = NormalizedEventCollection(
            endpoint=response.endpoint,
            query_parameters=response.request_params,
            retrieval_timestamp=response.retrieved_at_utc,
            event_count=len(local_events),
            api_event_count=api_event_count,
            local_event_count=len(local_events),
            local_filtered_out_count=local_filtered_out_count,
            events=local_events,
            duplicate_event_ids=duplicate_ids,
            bounding_box=bbox_model.to_dict() if bbox_model is not None else None,
            geometry_filter=geometry_filter,
            bbox_filter_note=BOUNDARY_NOTE if bbox_model is not None else None,
            exact_national_boundary_supported=False,
            national_boundary_note=BOUNDARY_NOTE if bbox_model is not None else None,
            usage_notes=[
                CATALOGUE_NATURE_NOTE,
                OPEN_EVENT_NOTE,
                GEOMETRY_NOTE,
            ],
            raw_response_reference=raw_reference,
        )

        normalized_reference = self.store.save_normalized_events(collection)

        previous_state = load_sync_state(
            self.store.sync_state_path,
            now=response.retrieved_at_utc,
        )
        new_state, summary = update_sync_state(
            previous_state,
            local_events,
            retrieved_at=response.retrieved_at_utc,
            raw_response_path=raw_reference.path,
            normalized_path=normalized_reference.path,
        )
        sync_state_reference = self.store.save_sync_state(new_state)

        metadata_reference = self.store.save_retrieval_metadata(
            response,
            raw_reference,
            normalized_reference=normalized_reference,
            event_count=len(local_events),
            event_ids=original_event_ids,
            api_event_count=api_event_count,
            unique_event_count=unique_event_count,
            local_event_count=len(local_events),
            local_filtered_out_count=local_filtered_out_count,
            duplicate_event_ids=duplicate_ids,
            sync_state_reference=sync_state_reference,
            bounding_box=bbox_model.to_dict() if bbox_model is not None else None,
            geometry_filter=geometry_filter,
            bbox_filter_note=BOUNDARY_NOTE if bbox_model is not None else None,
            exact_national_boundary_supported=False,
            national_boundary_note=BOUNDARY_NOTE if bbox_model is not None else None,
        )

        summary = summary.model_copy(
            update={
                "sync_state_path": sync_state_reference.path,
                "duplicate_event_ids": duplicate_ids,
            }
        )

        return EonetRetrievalResult(
            collection=collection,
            raw_response_file=raw_reference,
            retrieval_metadata_file=metadata_reference,
            normalized_file=normalized_reference,
            sync_state_file=sync_state_reference,
            sync_summary=summary,
        )

    async def fetch_wildfires_open(self, **kwargs: Any) -> EonetRetrievalResult:
        """Fetch currently open wildfire catalogue entries."""

        return await self.fetch_events(
            category="wildfires",
            status="open",
            **kwargs,
        )

    async def fetch_wildfires_closed(self, **kwargs: Any) -> EonetRetrievalResult:
        """Fetch closed wildfire catalogue entries."""

        return await self.fetch_events(
            category="wildfires",
            status="closed",
            **kwargs,
        )

    async def fetch_wildfires_date_range(
        self,
        start: date | datetime | str,
        end: date | datetime | str,
        *,
        status: str = "all",
        **kwargs: Any,
    ) -> EonetRetrievalResult:
        """Fetch wildfire events over a configurable historical date range."""

        return await self.fetch_events(
            category="wildfires",
            status=status,
            start=start,
            end=end,
            **kwargs,
        )

    async def fetch_algeria_wildfires(
        self,
        *,
        status: str = "all",
        **kwargs: Any,
    ) -> EonetRetrievalResult:
        """Fetch wildfire events using the Algeria initial bounding box.

        The API bbox filter is followed by a local geometry/bbox check.  Exact
        national-boundary filtering is not implemented.
        """

        return await self.fetch_events(
            category="wildfires",
            status=status,
            bbox=ALGERIA_BBOX,
            **kwargs,
        )

    # ------------------------------------------------------------------
    # Categories
    # ------------------------------------------------------------------

    async def fetch_categories(self) -> EonetCategoriesResult:
        """Fetch and preserve the current EONET category catalogue."""

        response = await self.connector.get_categories()
        raw_reference = self.store.save_raw_response(response)

        try:
            parsed = EonetCategoriesResponse.model_validate(response.payload)
        except ValueError as exc:
            raise InvalidEonetResponseError(
                f"NASA EONET categories payload failed schema validation: {exc}"
            ) from exc

        metadata_reference = self.store.save_retrieval_metadata(
            response,
            raw_reference,
            category_count=len(parsed.categories),
        )

        return EonetCategoriesResult(
            categories=list(parsed.categories),
            retrieved_at_utc=response.retrieved_at_utc,
            raw_response_file=raw_reference,
            retrieval_metadata_file=metadata_reference,
        )

    # ------------------------------------------------------------------
    # Retrieval scheduling helpers (no background loop)
    # ------------------------------------------------------------------

    def is_retrieval_due(
        self,
        last_retrieved_at: datetime | None,
        *,
        now: datetime | None = None,
    ) -> bool:
        """Return True when the configured interval has elapsed.

        This is a helper for a caller-owned scheduler.  The service never starts
        an infinite polling process automatically.
        """

        if last_retrieved_at is None:
            return True
        current = now or datetime.now(timezone.utc)
        if last_retrieved_at.tzinfo is None:
            last_retrieved_at = last_retrieved_at.replace(tzinfo=timezone.utc)
        else:
            last_retrieved_at = last_retrieved_at.astimezone(timezone.utc)
        if current.tzinfo is None:
            current = current.replace(tzinfo=timezone.utc)
        else:
            current = current.astimezone(timezone.utc)
        return current >= last_retrieved_at + timedelta(
            seconds=self.config.retrieval_interval_seconds
        )

    def next_retrieval_at(
        self,
        last_retrieved_at: datetime,
    ) -> datetime:
        """Return the earliest time the next manual/scheduled retrieval is due."""

        if last_retrieved_at.tzinfo is None:
            last_retrieved_at = last_retrieved_at.replace(tzinfo=timezone.utc)
        else:
            last_retrieved_at = last_retrieved_at.astimezone(timezone.utc)
        return last_retrieved_at + timedelta(
            seconds=self.config.retrieval_interval_seconds
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _coerce_bbox(
        value: BoundingBox | Sequence[float] | str | None,
    ) -> BoundingBox | None:
        if value is None:
            return None
        return BoundingBox.from_value(value)

    @staticmethod
    def _geometry_filter_name(bbox: BoundingBox | None) -> str:
        if bbox is None:
            return "none"
        if bbox == ALGERIA_BBOX:
            return "algeria_bbox"
        return "custom_bbox"

    @staticmethod
    def _normalized_event_intersects_bbox(
        event: NormalizedEvent,
        bbox: BoundingBox,
    ) -> bool:
        for geometry in event.geometry:
            if geometry_intersects_bbox(
                {"type": geometry.type, "coordinates": geometry.coordinates},
                bbox,
            ):
                return True
        return False
