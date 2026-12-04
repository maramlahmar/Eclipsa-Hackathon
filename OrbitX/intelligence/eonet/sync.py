"""Event synchronization helpers keyed by native EONET event IDs."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence

from .exceptions import EonetStorageError
from .schemas import (
    EonetSyncEntry,
    EonetSyncState,
    NormalizedEvent,
    SyncSummary,
)


def stable_event_hash(event: Mapping[str, Any]) -> str:
    """Return a stable hash of the raw event representation.

    The hash is used only to detect changes between retrievals.  It does not
    replace the raw event, which remains preserved on disk.
    """

    encoded = json.dumps(
        event,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def load_sync_state(
    path: Path,
    *,
    now: datetime | None = None,
) -> EonetSyncState:
    """Load the sync index, returning an empty one when it does not exist."""

    if not path.exists():
        return EonetSyncState(last_updated_at=now or datetime.now(timezone.utc))

    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise EonetStorageError(f"Could not read EONET sync state: {path}") from exc
    try:
        return EonetSyncState.model_validate_json(raw)
    except ValueError as exc:
        raise EonetStorageError(
            f"Invalid EONET sync state JSON: {path}"
        ) from exc


def update_sync_state(
    state: EonetSyncState,
    events: Sequence[NormalizedEvent],
    *,
    retrieved_at: datetime,
    raw_response_path: str,
    normalized_path: str,
) -> tuple[EonetSyncState, SyncSummary]:
    """Compare one normalized retrieval with the previous state.

    Events are identified only by their native EONET ID.  New and changed events
    are reported explicitly; unchanged events are still touched with the new
    retrieval timestamp.  Events absent from the current response remain in the
    state with their previous timestamps so their snapshots can still be traced.
    """

    entries = dict(state.events)
    new_ids: list[str] = []
    updated_ids: list[str] = []
    unchanged_ids: list[str] = []
    duplicate_ids: list[str] = []
    seen_ids: set[str] = set()

    for event in events:
        event_id = event.event_id
        if event_id in seen_ids:
            duplicate_ids.append(event_id)
            continue
        seen_ids.add(event_id)

        content_hash = event.original_event_reference.source_event_sha256
        previous = entries.get(event_id)

        if previous is None:
            new_ids.append(event_id)
            first_seen = retrieved_at
            last_changed = retrieved_at
        elif previous.content_sha256 != content_hash:
            updated_ids.append(event_id)
            first_seen = previous.first_seen_at
            last_changed = retrieved_at
        else:
            unchanged_ids.append(event_id)
            first_seen = previous.first_seen_at
            last_changed = previous.last_changed_at

        entries[event_id] = EonetSyncEntry(
            event_id=event_id,
            title=event.title,
            first_seen_at=first_seen,
            last_retrieved_at=retrieved_at,
            last_changed_at=last_changed,
            status=event.status,
            content_sha256=content_hash,
            last_raw_response_path=raw_response_path,
            last_normalized_path=normalized_path,
        )

    new_state = EonetSyncState(
        last_updated_at=retrieved_at,
        events=entries,
    )
    summary = SyncSummary(
        total_events=len(seen_ids),
        new_event_ids=sorted(new_ids),
        updated_event_ids=sorted(updated_ids),
        unchanged_event_ids=sorted(unchanged_ids),
        duplicate_event_ids=sorted(set(duplicate_ids)),
        last_retrieved_at=retrieved_at,
    )
    return new_state, summary
