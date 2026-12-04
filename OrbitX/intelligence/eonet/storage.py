"""Raw, processed and metadata storage for NASA EONET data.

The organizer-provided historical dataset is never touched by this module.
Dynamic API responses are preserved as exact JSON snapshots in the raw tree,
retrieval metadata is stored separately, and normalized events are written under
the processed-data tree.  Every snapshot uses an exclusive, timestamped filename
so earlier retrievals are never overwritten.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .schemas import (
    EonetApiResponse,
    EonetSyncState,
    NormalizedEventCollection,
    RetrievalMetadataRecord,
    StoredFileReference,
)
from .settings import default_data_root


_SAFE_LABEL_PATTERN = re.compile(r"[^A-Za-z0-9._-]+")


class EonetStore:
    """Persist raw EONET responses, metadata, normalized snapshots and state."""

    def __init__(self, data_root: Path | str | None = None) -> None:
        self.data_root = (
            Path(data_root).expanduser().resolve()
            if data_root is not None
            else default_data_root()
        )

    @property
    def raw_eonet_root(self) -> Path:
        return self.data_root / "01_RAW_DATA" / "02_NASA_EONET"

    @property
    def raw_dynamic_dir(self) -> Path:
        return self.raw_eonet_root / "DYNAMIC"

    @property
    def retrieval_metadata_dir(self) -> Path:
        return self.raw_eonet_root / "RETRIEVAL_METADATA"

    @property
    def historical_dir(self) -> Path:
        return self.raw_eonet_root / "HISTORICAL"

    @property
    def processed_eonet_dir(self) -> Path:
        return self.data_root / "02_PROCESSED_DATA" / "GEOSPATIAL" / "EONET"

    @property
    def sync_state_path(self) -> Path:
        return self.processed_eonet_dir / "sync_state.json"

    # ------------------------------------------------------------------
    # Raw responses
    # ------------------------------------------------------------------

    def save_raw_response(self, response: EonetApiResponse) -> StoredFileReference:
        """Preserve the exact API response body without overwriting anything."""

        content = response.raw_text.encode("utf-8")
        label = self._response_label(response)
        timestamp = self._timestamp(response.retrieved_at_utc)
        short_hash = hashlib.sha256(content).hexdigest()[:12]
        filename = (
            f"eonet_{response.resource}_{label}_"
            f"retrieved_{timestamp}_{short_hash}.json"
        )
        return self._write_bytes_exclusive(
            directory=self.raw_dynamic_dir,
            filename=filename,
            content=content,
            kind="raw_json",
        )

    # ------------------------------------------------------------------
    # Normalized snapshots
    # ------------------------------------------------------------------

    def save_normalized_events(
        self, collection: NormalizedEventCollection
    ) -> StoredFileReference:
        """Write a normalized event snapshot separately from the raw response."""

        payload = collection.to_serializable_dict()
        content = self._json_bytes(payload)
        label = self._collection_label(collection)
        timestamp = self._timestamp(collection.retrieval_timestamp)
        short_hash = hashlib.sha256(content).hexdigest()[:12]
        filename = (
            f"eonet_events_normalized_{label}_"
            f"retrieved_{timestamp}_{short_hash}.json"
        )
        return self._write_bytes_exclusive(
            directory=self.processed_eonet_dir,
            filename=filename,
            content=content,
            kind="normalized_json",
        )

    # ------------------------------------------------------------------
    # Retrieval metadata
    # ------------------------------------------------------------------

    def save_retrieval_metadata(
        self,
        response: EonetApiResponse,
        raw_reference: StoredFileReference,
        *,
        normalized_reference: StoredFileReference | None = None,
        event_count: int | None = None,
        event_ids: list[str] | None = None,
        category_count: int | None = None,
        api_event_count: int | None = None,
        unique_event_count: int | None = None,
        local_event_count: int | None = None,
        local_filtered_out_count: int | None = None,
        duplicate_event_ids: list[str] | None = None,
        sync_state_reference: StoredFileReference | None = None,
        bounding_box: dict[str, Any] | None = None,
        geometry_filter: str | None = None,
        bbox_filter_note: str | None = None,
        exact_national_boundary_supported: bool = False,
        national_boundary_note: str | None = None,
    ) -> StoredFileReference:
        """Write retrieval metadata next to, but separate from, raw responses."""

        record = RetrievalMetadataRecord(
            resource=response.resource,
            endpoint=response.endpoint,
            request_url=response.request_url,
            query_parameters=response.request_params,
            retrieved_at_utc=response.retrieved_at_utc,
            status_code=response.status_code,
            event_count=event_count,
            event_ids=event_ids or [],
            category_count=category_count,
            api_event_count=api_event_count,
            unique_event_count=unique_event_count,
            local_event_count=local_event_count,
            local_filtered_out_count=local_filtered_out_count,
            duplicate_event_ids=duplicate_event_ids or [],
            raw_response_file=raw_reference.path,
            raw_response_sha256=raw_reference.sha256,
            normalized_file=(
                normalized_reference.path if normalized_reference is not None else None
            ),
            normalized_sha256=(
                normalized_reference.sha256
                if normalized_reference is not None
                else None
            ),
            sync_state_file=(
                sync_state_reference.path if sync_state_reference is not None else None
            ),
            bounding_box=bounding_box,
            geometry_filter=geometry_filter,
            bbox_filter_note=bbox_filter_note,
            exact_national_boundary_supported=exact_national_boundary_supported,
            national_boundary_note=national_boundary_note,
            response_content_type=response.response_headers.get("content-type"),
        )
        content = self._json_bytes(record.model_dump(mode="json"))
        label = self._response_label(response)
        timestamp = self._timestamp(response.retrieved_at_utc)
        short_hash = hashlib.sha256(content).hexdigest()[:12]
        filename = (
            f"eonet_{response.resource}_metadata_{label}_"
            f"retrieved_{timestamp}_{short_hash}.json"
        )
        return self._write_bytes_exclusive(
            directory=self.retrieval_metadata_dir,
            filename=filename,
            content=content,
            kind="retrieval_metadata",
        )

    # ------------------------------------------------------------------
    # Synchronization state
    # ------------------------------------------------------------------

    def save_sync_state(self, state: EonetSyncState) -> StoredFileReference:
        """Atomically update the latest sync-state pointer.

        This is deliberately the only mutable file in the EONET storage tree.
        It points to current event state; every raw and normalized snapshot
        remains preserved separately.
        """

        payload = state.model_dump(mode="json")
        content = self._json_bytes(payload)
        target = self.sync_state_path
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(target.name + ".tmp")
        temporary.write_bytes(content)
        temporary.replace(target)
        return self._build_reference(target, content, "sync_state")

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _json_bytes(payload: Any) -> bytes:
        return (
            json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
        ).encode("utf-8")

    @staticmethod
    def _timestamp(value: datetime) -> str:
        return (
            value.astimezone(timezone.utc)
            .strftime("%Y%m%dT%H%M%S%fZ")
        )

    @staticmethod
    def _safe_label(value: str) -> str:
        cleaned = _SAFE_LABEL_PATTERN.sub("_", value).strip("._-")
        return cleaned[:60] or "all"

    @staticmethod
    def _compact_value(key: str, value: str) -> str:
        if key in {"start", "end"}:
            return value.replace("-", "")
        return value

    def _response_label(self, response: EonetApiResponse) -> str:
        if response.resource == "categories":
            return "catalog"
        parts: list[str] = []
        for key in (
            "category",
            "source",
            "status",
            "days",
            "start",
            "end",
        ):
            value = response.request_params.get(key)
            if value:
                parts.append(f"{key}-{self._compact_value(key, value)}")
        if response.request_params.get("bbox"):
            # The exact bbox and limit are recorded in metadata; short markers
            # keep Windows paths below the traditional 260-character limit.
            parts.append("bbox")
        return self._safe_label("_".join(parts) if parts else "all")

    def _collection_label(self, collection: NormalizedEventCollection) -> str:
        parts: list[str] = []
        for key in (
            "category",
            "source",
            "status",
            "days",
            "start",
            "end",
        ):
            value = collection.query_parameters.get(key)
            if value:
                parts.append(f"{key}-{self._compact_value(key, value)}")
        if collection.query_parameters.get("bbox"):
            parts.append("bbox")
        return self._safe_label("_".join(parts) if parts else "all")

    def _write_bytes_exclusive(
        self,
        directory: Path,
        filename: str,
        content: bytes,
        kind: str,
    ) -> StoredFileReference:
        directory.mkdir(parents=True, exist_ok=True)
        target = directory / filename
        if target.exists():
            target = self._unique_path(target)
        try:
            with target.open("xb") as handle:
                handle.write(content)
        except FileExistsError:
            target = self._unique_path(target)
            with target.open("xb") as handle:
                handle.write(content)
        return self._build_reference(target, content, kind)

    @staticmethod
    def _unique_path(path: Path) -> Path:
        stem = path.stem
        suffix = path.suffix
        for index in range(1, 10_000):
            candidate = path.with_name(f"{stem}_{index}{suffix}")
            if not candidate.exists():
                return candidate
        raise RuntimeError(f"Could not allocate a unique file name for {path}")

    def _build_reference(
        self,
        path: Path,
        content: bytes,
        kind: str,
    ) -> StoredFileReference:
        resolved = path.resolve()
        try:
            relative = resolved.relative_to(self.data_root).as_posix()
        except ValueError:
            relative = resolved.as_posix()
        return StoredFileReference(
            kind=kind,  # type: ignore[arg-type]
            path=relative,
            sha256=hashlib.sha256(content).hexdigest(),
            size_bytes=len(content),
            stored_at_utc=datetime.now(timezone.utc),
        )
