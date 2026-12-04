"""Pydantic schemas for the NASA EONET v3 integration.

The raw models mirror the useful parts of the official API while allowing
unknown fields to survive validation (``extra="allow"``).  The normalized
models use explicit source-neutral field names and keep raw event references so
processed output can always be traced back to the preserved API response.

Important distinctions preserved by these models:

* event creation time (not supplied by EONET v3 for these events),
* geometry observation time,
* event closure time,
* API retrieval time.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


DATA_SOURCE = "NASA EONET v3"
DATASET_NAME = "NASA EONET events"
EVENT_STATUS = Literal["open", "closed", "unknown"]


def _ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


class EonetCategory(BaseModel):
    """An EONET category object, preserving unknown fields."""

    model_config = ConfigDict(extra="allow", frozen=True)

    id: str | None = None
    title: str | None = None
    link: str | None = None
    description: str | None = None
    layers: str | None = None


class EonetSource(BaseModel):
    """An EONET source object, preserving unknown fields."""

    model_config = ConfigDict(extra="allow", frozen=True)

    id: str | None = None
    url: str | None = None


class EonetGeometry(BaseModel):
    """One raw EONET geometry observation.

    Magnitude values are kept per observation because the official API attaches
    them to geometry entries, not necessarily to the event root.
    """

    model_config = ConfigDict(extra="allow", frozen=True, allow_inf_nan=False)

    date: str | None = None
    type: str | None = None
    coordinates: Any = None
    magnitudeValue: Any = None
    magnitudeUnit: str | None = None
    magnitudeDescription: str | None = None


class EonetEvent(BaseModel):
    """One raw EONET event, with all useful source fields preserved."""

    model_config = ConfigDict(extra="allow", frozen=True, allow_inf_nan=False)

    id: str
    title: str | None = None
    description: str | None = None
    link: str | None = None
    closed: str | None = None
    categories: list[EonetCategory] = Field(default_factory=list)
    sources: list[EonetSource] = Field(default_factory=list)
    geometry: list[EonetGeometry] = Field(default_factory=list)
    magnitudeValue: Any = None
    magnitudeUnit: str | None = None
    magnitudeDescription: str | None = None


class EonetEventsResponse(BaseModel):
    """Raw envelope returned by ``GET /events``."""

    model_config = ConfigDict(extra="allow", frozen=True)

    title: str | None = None
    description: str | None = None
    link: str | None = None
    events: list[EonetEvent] = Field(default_factory=list)


class EonetCategoriesResponse(BaseModel):
    """Raw envelope returned by ``GET /categories``."""

    model_config = ConfigDict(extra="allow", frozen=True)

    title: str | None = None
    description: str | None = None
    link: str | None = None
    categories: list[EonetCategory] = Field(default_factory=list)


class EonetApiResponse(BaseModel):
    """Original EONET response plus request and retrieval context."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    resource: Literal["events", "categories"]
    endpoint: str
    request_url: str
    status_code: int
    retrieved_at_utc: datetime
    request_params: dict[str, str] = Field(default_factory=dict)
    payload: dict[str, Any]
    raw_text: str = Field(
        ...,
        repr=False,
        description="Exact response body text, used to preserve the raw JSON.",
    )
    response_headers: dict[str, str] = Field(default_factory=dict)

    @field_validator("retrieved_at_utc")
    @classmethod
    def _normalise_retrieved(cls, value: datetime) -> datetime:
        return _ensure_utc(value)


class StoredFileReference(BaseModel):
    """Reference to a preserved raw, processed or metadata file."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: Literal[
        "raw_json",
        "retrieval_metadata",
        "normalized_json",
        "sync_state",
    ]
    path: str = Field(
        ...,
        description="Path relative to the configured data root when possible.",
    )
    sha256: str
    size_bytes: int = Field(..., ge=0)
    stored_at_utc: datetime

    @field_validator("stored_at_utc")
    @classmethod
    def _normalise_stored(cls, value: datetime) -> datetime:
        return _ensure_utc(value)


class OriginalEventReference(BaseModel):
    """Traceability back to the preserved raw event."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    event_id: str
    api_endpoint: str
    raw_response_path: str | None = None
    source_event_sha256: str


class NormalizedGeometryObservation(BaseModel):
    """A normalized EONET geometry observation.

    Invalid coordinates are preserved and flagged rather than silently dropped.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    date: str | None = None
    type: str | None = None
    coordinates: Any = None
    magnitude_value: float | None = None
    magnitude_unit: str | None = None
    magnitude_description: str | None = None
    is_valid_geometry: bool = False
    validation_errors: list[str] = Field(default_factory=list)
    validation_warnings: list[str] = Field(default_factory=list)
    additional_fields: dict[str, Any] = Field(default_factory=dict)


class NormalizedEvent(BaseModel):
    """Internal, normalized representation of one EONET event."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    event_id: str
    title: str | None = None
    description: str | None = None
    link: str | None = None
    categories: list[EonetCategory] = Field(default_factory=list)
    status: EVENT_STATUS = "unknown"
    created_at: datetime | None = Field(
        default=None,
        description=(
            "EONET v3 does not provide an event-creation timestamp. This stays "
            "null; do not confuse it with the first geometry observation."
        ),
    )
    first_observation_at: str | None = None
    last_observation_at: str | None = None
    closed_at: str | None = None
    geometry: list[NormalizedGeometryObservation] = Field(default_factory=list)
    sources: list[EonetSource] = Field(default_factory=list)
    magnitude_value: float | None = None
    magnitude_unit: str | None = None
    magnitude_description: str | None = None
    magnitude_observation_date: str | None = None
    original_event_reference: OriginalEventReference
    data_source: Literal["NASA EONET v3"] = DATA_SOURCE
    retrieval_timestamp: datetime
    additional_fields: dict[str, Any] = Field(default_factory=dict)

    @field_validator("retrieval_timestamp")
    @classmethod
    def _normalise_retrieval(cls, value: datetime) -> datetime:
        return _ensure_utc(value)


class NormalizedEventCollection(BaseModel):
    """A normalized EONET event snapshot plus retrieval context."""

    model_config = ConfigDict(extra="forbid")

    data_source: Literal["NASA EONET v3"] = DATA_SOURCE
    dataset_name: str = DATASET_NAME
    endpoint: str
    query_parameters: dict[str, str] = Field(default_factory=dict)
    retrieval_timestamp: datetime
    event_count: int = Field(..., ge=0)
    api_event_count: int | None = Field(default=None, ge=0)
    local_event_count: int | None = Field(default=None, ge=0)
    local_filtered_out_count: int | None = Field(default=None, ge=0)
    events: list[NormalizedEvent] = Field(default_factory=list)
    duplicate_event_ids: list[str] = Field(default_factory=list)
    bounding_box: dict[str, Any] | None = None
    geometry_filter: str = "none"
    bbox_filter_note: str | None = None
    exact_national_boundary_supported: bool = False
    national_boundary_note: str | None = None
    usage_notes: list[str] = Field(default_factory=list)
    raw_response_reference: StoredFileReference | None = None

    @field_validator("retrieval_timestamp")
    @classmethod
    def _normalise_retrieval(cls, value: datetime) -> datetime:
        return _ensure_utc(value)

    def to_serializable_dict(self) -> dict[str, Any]:
        """Return the representation written to processed storage."""

        return self.model_dump(mode="json")


class EonetSyncEntry(BaseModel):
    """Latest synchronization state for one EONET event ID."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    event_id: str
    title: str | None = None
    first_seen_at: datetime
    last_retrieved_at: datetime
    last_changed_at: datetime | None = None
    status: EVENT_STATUS = "unknown"
    content_sha256: str
    last_raw_response_path: str | None = None
    last_normalized_path: str | None = None

    @field_validator("first_seen_at", "last_retrieved_at", "last_changed_at")
    @classmethod
    def _normalise_times(cls, value: datetime | None) -> datetime | None:
        return _ensure_utc(value) if value is not None else None


class EonetSyncState(BaseModel):
    """File-backed synchronization index keyed by original EONET event ID."""

    model_config = ConfigDict(extra="forbid")

    data_source: Literal["NASA EONET v3"] = DATA_SOURCE
    last_updated_at: datetime
    events: dict[str, EonetSyncEntry] = Field(default_factory=dict)

    @field_validator("last_updated_at")
    @classmethod
    def _normalise_updated(cls, value: datetime) -> datetime:
        return _ensure_utc(value)


class SyncSummary(BaseModel):
    """Result of comparing one retrieval against the previous sync state."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    total_events: int = Field(..., ge=0)
    new_event_ids: list[str] = Field(default_factory=list)
    updated_event_ids: list[str] = Field(default_factory=list)
    unchanged_event_ids: list[str] = Field(default_factory=list)
    duplicate_event_ids: list[str] = Field(default_factory=list)
    last_retrieved_at: datetime
    sync_state_path: str | None = None

    @field_validator("last_retrieved_at")
    @classmethod
    def _normalise_retrieved(cls, value: datetime) -> datetime:
        return _ensure_utc(value)


class RetrievalMetadataRecord(BaseModel):
    """Metadata written alongside a preserved raw API response."""

    model_config = ConfigDict(extra="forbid")

    data_source: Literal["NASA EONET v3"] = DATA_SOURCE
    resource: Literal["events", "categories"]
    endpoint: str
    request_url: str
    query_parameters: dict[str, str] = Field(default_factory=dict)
    retrieved_at_utc: datetime
    status_code: int
    event_count: int | None = Field(default=None, ge=0)
    event_ids: list[str] = Field(default_factory=list)
    category_count: int | None = Field(default=None, ge=0)
    api_event_count: int | None = Field(default=None, ge=0)
    unique_event_count: int | None = Field(default=None, ge=0)
    local_event_count: int | None = Field(default=None, ge=0)
    local_filtered_out_count: int | None = Field(default=None, ge=0)
    duplicate_event_ids: list[str] = Field(default_factory=list)
    raw_response_file: str
    raw_response_sha256: str
    normalized_file: str | None = None
    normalized_sha256: str | None = None
    sync_state_file: str | None = None
    bounding_box: dict[str, Any] | None = None
    geometry_filter: str | None = None
    bbox_filter_note: str | None = None
    exact_national_boundary_supported: bool = False
    national_boundary_note: str | None = None
    response_content_type: str | None = None

    @field_validator("retrieved_at_utc")
    @classmethod
    def _normalise_retrieved(cls, value: datetime) -> datetime:
        return _ensure_utc(value)


class EonetRetrievalResult(BaseModel):
    """Everything returned by one persisted event retrieval."""

    model_config = ConfigDict(extra="forbid")

    collection: NormalizedEventCollection
    raw_response_file: StoredFileReference
    retrieval_metadata_file: StoredFileReference
    normalized_file: StoredFileReference
    sync_state_file: StoredFileReference
    sync_summary: SyncSummary


class EonetCategoriesResult(BaseModel):
    """Categories returned by ``GET /categories`` plus storage references."""

    model_config = ConfigDict(extra="forbid")

    categories: list[EonetCategory] = Field(default_factory=list)
    retrieved_at_utc: datetime
    raw_response_file: StoredFileReference
    retrieval_metadata_file: StoredFileReference

    @field_validator("retrieved_at_utc")
    @classmethod
    def _normalise_retrieved(cls, value: datetime) -> datetime:
        return _ensure_utc(value)
