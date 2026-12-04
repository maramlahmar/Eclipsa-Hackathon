"""Tests for NASA EONET normalization, storage and synchronization."""

from __future__ import annotations

import asyncio
import copy
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest

from intelligence.eonet.geometry import ALGERIA_BBOX, BoundingBox
from intelligence.eonet.service import EonetService
from intelligence.eonet.settings import EonetConfig
from intelligence.eonet.storage import EonetStore

from .conftest import RETRIEVED_AT, FakeConnector


def run(coroutine):
    return asyncio.run(coroutine)


def make_service(
    tmp_path: Path,
    events_payload: dict[str, Any] | None = None,
    categories_payload: dict[str, Any] | None = None,
    *,
    retrieved_at: datetime = RETRIEVED_AT,
) -> EonetService:
    config = EonetConfig(data_root=tmp_path)
    connector = FakeConnector(
        events_payload=events_payload,
        categories_payload=categories_payload,
        retrieved_at=retrieved_at,
    )
    return EonetService(
        config=config,
        connector=connector,
        store=EonetStore(tmp_path),
    )


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def raw_files(tmp_path: Path) -> list[Path]:
    return sorted((tmp_path / "01_RAW_DATA" / "02_NASA_EONET" / "DYNAMIC").glob("*.json"))


def metadata_files(tmp_path: Path) -> list[Path]:
    return sorted(
        (tmp_path / "01_RAW_DATA" / "02_NASA_EONET" / "RETRIEVAL_METADATA").glob(
            "*.json"
        )
    )


def normalized_files(tmp_path: Path) -> list[Path]:
    return sorted(
        path
        for path in (tmp_path / "02_PROCESSED_DATA" / "GEOSPATIAL" / "EONET").glob(
            "*.json"
        )
        if path.name != "sync_state.json"
    )


def test_successful_retrieval_normalization_and_separate_storage(
    sample_events_payload, tmp_path
):
    service = make_service(tmp_path, sample_events_payload)
    result = run(service.fetch_events(category="wildfires", status="all"))

    collection = result.collection
    assert collection.event_count == 2
    assert collection.api_event_count == 2
    assert collection.local_event_count == 2
    assert collection.local_filtered_out_count == 0
    assert collection.duplicate_event_ids == []
    assert collection.geometry_filter == "none"
    assert collection.exact_national_boundary_supported is False
    assert any("not a replacement for NASA FIRMS" in note for note in collection.usage_notes)

    assert result.raw_response_file.path.startswith(
        "01_RAW_DATA/02_NASA_EONET/DYNAMIC/"
    )
    assert result.retrieval_metadata_file.path.startswith(
        "01_RAW_DATA/02_NASA_EONET/RETRIEVAL_METADATA/"
    )
    assert result.normalized_file.path.startswith(
        "02_PROCESSED_DATA/GEOSPATIAL/EONET/"
    )

    raw_path = tmp_path / result.raw_response_file.path
    metadata_path = tmp_path / result.retrieval_metadata_file.path
    normalized_path = tmp_path / result.normalized_file.path
    assert raw_path.exists()
    assert metadata_path.exists()
    assert normalized_path.exists()

    assert read_json(raw_path) == sample_events_payload
    stored = read_json(normalized_path)
    assert stored["raw_response_reference"]["path"] == result.raw_response_file.path
    assert "raw_text" not in stored
    assert stored["event_count"] == 2

    first = stored["events"][0]
    assert first["event_id"] == "EONET_1"
    assert first["title"] == "Wildfire Test, Algeria"
    assert first["link"].endswith("/EONET_1")
    assert first["description"] == "Synthetic test wildfire"
    assert first["status"] == "open"
    assert first["created_at"] is None
    assert first["closed_at"] is None
    assert first["first_observation_at"] == "2026-11-30T10:00:00Z"
    assert first["last_observation_at"] == "2026-11-30T10:00:00Z"
    assert first["categories"][0]["id"] == "wildfires"
    assert first["sources"][0]["id"] == "IRWIN"
    assert first["geometry"][0]["type"] == "Point"
    assert first["geometry"][0]["coordinates"] == [3.0, 36.7]
    assert first["geometry"][0]["magnitude_value"] == 100.0
    assert first["magnitude_value"] == 100.0
    assert first["magnitude_unit"] == "acres"
    assert first["original_event_reference"]["raw_response_path"] == (
        result.raw_response_file.path
    )

    second = stored["events"][1]
    assert second["event_id"] == "EONET_2"
    assert second["status"] == "closed"
    assert second["closed_at"] == "2026-11-29T00:00:00Z"
    assert second["geometry"][0]["type"] == "Polygon"
    assert second["geometry"][0]["magnitude_value"] == 500.0

    metadata = read_json(metadata_path)
    assert metadata["resource"] == "events"
    assert metadata["endpoint"] == "https://example.test/api/v3/events"
    assert metadata["query_parameters"]["category"] == "wildfires"
    assert metadata["query_parameters"]["status"] == "all"
    assert metadata["event_count"] == 2
    assert metadata["event_ids"] == ["EONET_1", "EONET_2"]
    assert metadata["api_event_count"] == 2
    assert metadata["unique_event_count"] == 2
    assert metadata["local_event_count"] == 2
    assert metadata["raw_response_file"] == result.raw_response_file.path
    assert metadata["normalized_file"] == result.normalized_file.path
    assert metadata["sync_state_file"] == result.sync_state_file.path
    assert metadata["duplicate_event_ids"] == []
    assert metadata["retrieved_at_utc"].startswith("2026-12-04T12:00:00")

    assert result.sync_summary.new_event_ids == ["EONET_1", "EONET_2"]
    assert result.sync_summary.total_events == 2
    state = read_json(tmp_path / result.sync_state_file.path)
    assert state["events"]["EONET_1"]["status"] == "open"
    assert state["events"]["EONET_1"]["last_raw_response_path"] == (
        result.raw_response_file.path
    )


def test_empty_event_response_is_persisted(tmp_path):
    payload = {"title": "EONET Events", "events": []}
    service = make_service(tmp_path, payload)

    result = run(service.fetch_wildfires_open())

    assert result.collection.event_count == 0
    assert result.collection.events == []
    assert result.sync_summary.total_events == 0
    assert (tmp_path / result.raw_response_file.path).exists()
    assert (tmp_path / result.normalized_file.path).exists()
    stored = read_json(tmp_path / result.normalized_file.path)
    assert stored["events"] == []


def test_missing_optional_fields_are_safe(tmp_path):
    payload = {
        "title": "EONET Events",
        "events": [
            {
                "id": "EONET_MIN",
                "title": "Minimal event",
                "categories": [{"id": "wildfires", "title": "Wildfires"}],
                "geometry": [
                    {
                        "date": "2026-11-30T00:00:00Z",
                        "type": "Point",
                        "coordinates": [3.0, 36.7],
                    }
                ],
            }
        ],
    }
    service = make_service(tmp_path, payload)

    result = run(service.fetch_events(category="wildfires"))
    event = result.collection.events[0]

    assert event.description is None
    assert event.link is None
    assert event.sources == []
    assert event.status == "unknown"
    assert event.closed_at is None
    assert event.created_at is None
    assert event.magnitude_value is None
    assert event.geometry[0].magnitude_value is None
    assert event.original_event_reference.raw_response_path is not None


def test_multiple_geometry_observations_and_latest_magnitude(tmp_path):
    payload = {
        "title": "EONET Events",
        "events": [
            {
                "id": "EONET_MULTI",
                "title": "Multi-observation wildfire",
                "closed": None,
                "categories": [{"id": "wildfires", "title": "Wildfires"}],
                "geometry": [
                    {
                        "date": "2026-11-29T00:00:00Z",
                        "type": "Point",
                        "coordinates": [3.0, 36.7],
                        "magnitudeValue": 10.0,
                        "magnitudeUnit": "acres",
                    },
                    {
                        "date": "2026-11-30T00:00:00Z",
                        "type": "Polygon",
                        "coordinates": [
                            [
                                [3.0, 36.7],
                                [3.1, 36.7],
                                [3.1, 36.8],
                                [3.0, 36.8],
                                [3.0, 36.7],
                            ]
                        ],
                        "magnitudeValue": 20.0,
                        "magnitudeUnit": "hectare",
                        "magnitudeDescription": "latest reported area",
                    },
                ],
            }
        ],
    }
    service = make_service(tmp_path, payload)

    result = run(service.fetch_events(category="wildfires"))
    event = result.collection.events[0]

    assert len(event.geometry) == 2
    assert event.geometry[0].type == "Point"
    assert event.geometry[1].type == "Polygon"
    assert event.first_observation_at == "2026-11-29T00:00:00Z"
    assert event.last_observation_at == "2026-11-30T00:00:00Z"
    assert event.magnitude_value == 20.0
    assert event.magnitude_unit == "hectare"
    assert event.magnitude_description == "latest reported area"
    assert event.magnitude_observation_date == "2026-11-30T00:00:00Z"


def test_invalid_coordinates_are_preserved_and_flagged(tmp_path):
    payload = {
        "title": "EONET Events",
        "events": [
            {
                "id": "EONET_BAD",
                "title": "Invalid coordinate wildfire",
                "closed": None,
                "categories": [{"id": "wildfires", "title": "Wildfires"}],
                "geometry": [
                    {
                        "date": "2026-11-30T00:00:00Z",
                        "type": "Point",
                        "coordinates": [200.0, 100.0],
                    }
                ],
            }
        ],
    }
    service = make_service(tmp_path, payload)

    result = run(service.fetch_events(category="wildfires"))
    geometry = result.collection.events[0].geometry[0]
    assert geometry.is_valid_geometry is False
    assert geometry.validation_errors
    assert geometry.coordinates == [200.0, 100.0]

    filtered = run(service.fetch_algeria_wildfires(status="all"))
    assert filtered.collection.api_event_count == 1
    assert filtered.collection.local_event_count == 0
    assert filtered.collection.local_filtered_out_count == 1
    raw = read_json(tmp_path / filtered.raw_response_file.path)
    assert raw["events"][0]["geometry"][0]["coordinates"] == [200.0, 100.0]


def test_duplicate_event_ids_are_deduplicated(tmp_path):
    payload = {
        "title": "EONET Events",
        "events": [
            {
                "id": "EONET_DUP",
                "title": "First occurrence",
                "closed": None,
                "categories": [{"id": "wildfires", "title": "Wildfires"}],
                "geometry": [
                    {
                        "date": "2026-11-30T00:00:00Z",
                        "type": "Point",
                        "coordinates": [3.0, 36.7],
                    }
                ],
            },
            {
                "id": "EONET_DUP",
                "title": "Second occurrence",
                "closed": None,
                "categories": [{"id": "wildfires", "title": "Wildfires"}],
                "geometry": [
                    {
                        "date": "2026-12-01T00:00:00Z",
                        "type": "Point",
                        "coordinates": [4.0, 35.0],
                    }
                ],
            },
        ],
    }
    service = make_service(tmp_path, payload)

    result = run(service.fetch_events(category="wildfires"))

    assert result.collection.event_count == 1
    assert result.collection.events[0].title == "First occurrence"
    assert result.collection.duplicate_event_ids == ["EONET_DUP"]
    assert result.sync_summary.duplicate_event_ids == ["EONET_DUP"]
    state = read_json(tmp_path / result.sync_state_file.path)
    assert len(state["events"]) == 1
    metadata = read_json(tmp_path / result.retrieval_metadata_file.path)
    assert metadata["event_ids"] == ["EONET_DUP", "EONET_DUP"]
    assert metadata["duplicate_event_ids"] == ["EONET_DUP"]


def test_new_and_unchanged_event_detection(sample_events_payload, tmp_path):
    service = make_service(tmp_path, sample_events_payload)

    first = run(service.fetch_events(category="wildfires"))
    second = run(service.fetch_events(category="wildfires"))

    assert first.sync_summary.new_event_ids == ["EONET_1", "EONET_2"]
    assert first.sync_summary.updated_event_ids == []
    assert second.sync_summary.new_event_ids == []
    assert second.sync_summary.updated_event_ids == []
    assert second.sync_summary.unchanged_event_ids == ["EONET_1", "EONET_2"]


def test_updated_event_detection(sample_events_payload, tmp_path):
    service = make_service(tmp_path, copy.deepcopy(sample_events_payload))

    first = run(service.fetch_events(category="wildfires"))
    assert first.sync_summary.new_event_ids == ["EONET_1", "EONET_2"]

    changed = copy.deepcopy(sample_events_payload)
    changed["events"][0]["title"] = "Wildfire Test, updated"
    changed["events"][0]["geometry"][0]["coordinates"] = [3.1, 36.8]
    service.connector.events_payload = changed

    second = run(service.fetch_events(category="wildfires"))

    assert second.sync_summary.new_event_ids == []
    assert second.sync_summary.updated_event_ids == ["EONET_1"]
    assert second.sync_summary.unchanged_event_ids == ["EONET_2"]
    stored = read_json(tmp_path / second.normalized_file.path)
    updated = next(event for event in stored["events"] if event["event_id"] == "EONET_1")
    assert updated["title"] == "Wildfire Test, updated"
    assert updated["geometry"][0]["coordinates"] == [3.1, 36.8]


def test_historical_snapshots_are_preserved(sample_events_payload, tmp_path):
    first_time = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)
    second_time = datetime(2026, 12, 4, 13, 0, tzinfo=timezone.utc)
    service = make_service(
        tmp_path,
        sample_events_payload,
        retrieved_at=first_time,
    )

    first = run(service.fetch_events(category="wildfires"))
    first_raw_content = (tmp_path / first.raw_response_file.path).read_bytes()

    service.connector.retrieved_at = second_time
    second = run(service.fetch_events(category="wildfires"))

    assert first.raw_response_file.path != second.raw_response_file.path
    assert first.normalized_file.path != second.normalized_file.path
    assert (tmp_path / first.raw_response_file.path).read_bytes() == first_raw_content
    assert len(raw_files(tmp_path)) == 2
    assert len(normalized_files(tmp_path)) == 2
    assert len(metadata_files(tmp_path)) == 2

    first_normalized = read_json(tmp_path / first.normalized_file.path)
    second_normalized = read_json(tmp_path / second.normalized_file.path)
    assert first_normalized["retrieval_timestamp"] != second_normalized[
        "retrieval_timestamp"
    ]
    assert first_normalized["events"][0]["event_id"] == "EONET_1"


def test_algeria_bbox_filtering_distinguishes_api_and_local_counts(
    sample_events_payload, tmp_path
):
    service = make_service(tmp_path, sample_events_payload)

    result = run(service.fetch_algeria_wildfires(status="all"))

    assert service.connector.calls[0]["bbox"] == ALGERIA_BBOX
    assert result.collection.query_parameters["bbox"] == "-8.7,37.1,12,18.9"
    assert result.collection.api_event_count == 2
    assert result.collection.local_event_count == 1
    assert result.collection.local_filtered_out_count == 1
    assert [event.event_id for event in result.collection.events] == ["EONET_1"]
    assert result.collection.geometry_filter == "algeria_bbox"
    assert result.collection.exact_national_boundary_supported is False
    assert "bounding box" in (result.collection.national_boundary_note or "").lower()

    raw = read_json(tmp_path / result.raw_response_file.path)
    assert {event["id"] for event in raw["events"]} == {"EONET_1", "EONET_2"}
    stored = read_json(tmp_path / result.normalized_file.path)
    assert [event["event_id"] for event in stored["events"]] == ["EONET_1"]

    metadata = read_json(tmp_path / result.retrieval_metadata_file.path)
    assert metadata["api_event_count"] == 2
    assert metadata["unique_event_count"] == 2
    assert metadata["local_event_count"] == 1
    assert metadata["local_filtered_out_count"] == 1
    assert metadata["geometry_filter"] == "algeria_bbox"
    assert metadata["exact_national_boundary_supported"] is False
    assert metadata["bounding_box"]["eonet_order"] == [-8.7, 37.1, 12.0, 18.9]


def test_polygon_geometry_inside_algeria_is_matched(tmp_path):
    payload = {
        "title": "EONET Events",
        "events": [
            {
                "id": "EONET_POLY",
                "title": "Polygon wildfire",
                "closed": None,
                "categories": [{"id": "wildfires", "title": "Wildfires"}],
                "geometry": [
                    {
                        "date": "2026-11-30T00:00:00Z",
                        "type": "Polygon",
                        "coordinates": [
                            [
                                [2.8, 36.5],
                                [3.2, 36.5],
                                [3.2, 36.9],
                                [2.8, 36.9],
                                [2.8, 36.5],
                            ]
                        ],
                    }
                ],
            }
        ],
    }
    service = make_service(tmp_path, payload)

    result = run(service.fetch_algeria_wildfires())

    assert result.collection.api_event_count == 1
    assert result.collection.local_event_count == 1
    assert result.collection.events[0].geometry[0].type == "Polygon"


def test_categories_are_retrieved_and_preserved(sample_categories_payload, tmp_path):
    service = make_service(tmp_path, categories_payload=sample_categories_payload)

    result = run(service.fetch_categories())

    assert [category.id for category in result.categories] == ["wildfires", "floods"]
    assert result.raw_response_file.path.startswith(
        "01_RAW_DATA/02_NASA_EONET/DYNAMIC/"
    )
    assert result.retrieval_metadata_file.path.startswith(
        "01_RAW_DATA/02_NASA_EONET/RETRIEVAL_METADATA/"
    )
    raw = read_json(tmp_path / result.raw_response_file.path)
    assert raw == sample_categories_payload
    metadata = read_json(tmp_path / result.retrieval_metadata_file.path)
    assert metadata["resource"] == "categories"
    assert metadata["category_count"] == 2
    assert metadata["event_count"] is None
    assert metadata["raw_response_file"] == result.raw_response_file.path


def test_retrieval_interval_is_configurable_without_background_loop(tmp_path):
    service = make_service(tmp_path)
    now = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)
    last = now - timedelta(hours=2)

    assert service.config.retrieval_interval_seconds == 3600
    assert service.is_retrieval_due(last, now=now) is True
    assert service.is_retrieval_due(
        now - timedelta(minutes=30), now=now
    ) is False
    assert service.next_retrieval_at(last) == last + timedelta(hours=1)
