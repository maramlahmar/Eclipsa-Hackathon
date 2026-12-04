#!/usr/bin/env python3
"""Audit the organizer-provided NASA EONET file without modifying it.

Usage (from the OrbitX repository root):
    python scripts/audit_eonet_dataset.py
    python scripts/audit_eonet_dataset.py --json
    python scripts/audit_eonet_dataset.py --output audit.json --json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from intelligence.eonet.geometry import (  # noqa: E402
    ALGERIA_BBOX,
    ALGERIA_BBOX_NOTE,
    event_intersects_bbox,
    geometry_type_counts,
    validate_geometry,
)

DEFAULT_DATASET = (
    REPO_ROOT
    / "data"
    / "01_RAW_DATA"
    / "02_NASA_EONET"
    / "HISTORICAL"
    / "eonet_curated_events_5000.json"
)

OFFICIAL_TOP_LEVEL_FIELDS = ("title", "description", "link", "events")
OFFICIAL_EVENT_FIELDS = (
    "id",
    "title",
    "description",
    "link",
    "closed",
    "categories",
    "sources",
    "geometry",
)
OFFICIAL_GEOMETRY_FIELDS = (
    "date",
    "type",
    "coordinates",
    "magnitudeValue",
    "magnitudeUnit",
    "magnitudeDescription",
)

TITLE_PATTERN = re.compile(
    r"^(Wildfires|Floods|Severe Storms|Dust and Haze) Event Sector \d+$"
)


def _field_summary(objects: list[Any]) -> dict[str, dict[str, Any]]:
    counts: Counter[str] = Counter()
    types: dict[str, Counter[str]] = defaultdict(Counter)
    for item in objects:
        if not isinstance(item, dict):
            continue
        for key, value in item.items():
            counts[key] += 1
            types[key][type(value).__name__] += 1
    return {
        key: {
            "present": counts[key],
            "missing": len(objects) - counts[key],
            "types": dict(types[key]),
        }
        for key in sorted(counts)
    }


def _parse_timestamp(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return parsed.astimezone(timezone.utc)


def audit(dataset_path: Path) -> dict[str, Any]:
    raw_bytes = dataset_path.read_bytes()
    sha256 = hashlib.sha256(raw_bytes).hexdigest()

    result: dict[str, Any] = {
        "dataset_path": dataset_path.as_posix(),
        "file_size_bytes": len(raw_bytes),
        "sha256": sha256,
        "json_valid": False,
        "top_level_type": None,
        "top_level_keys": [],
        "missing_top_level_fields": [],
        "event_count": 0,
        "title": None,
    }

    try:
        data = json.loads(raw_bytes.decode("utf-8"))
        result["json_valid"] = True
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        result["json_error"] = str(exc)
        return result

    result["top_level_type"] = type(data).__name__
    if isinstance(data, dict):
        result["top_level_keys"] = list(data.keys())
        result["missing_top_level_fields"] = [
            field for field in OFFICIAL_TOP_LEVEL_FIELDS if field not in data
        ]
        result["title"] = data.get("title")
        events = data.get("events")
    else:
        events = data

    if not isinstance(events, list):
        result["error"] = "top-level 'events' is not a list"
        return result

    result["event_count"] = len(events)
    result["event_field_summary"] = _field_summary(events)

    category_memberships: Counter[str] = Counter()
    category_titles: dict[str, Any] = {}
    category_field_summary: list[dict[str, Any]] = []
    source_field_summary: list[dict[str, Any]] = []
    geometry_field_summary: list[dict[str, Any]] = []
    events_with_category = 0
    events_with_multiple_categories = 0

    geometry_observation_count = 0
    geometry_event_type_counts: Counter[str] = Counter()
    events_with_geometry = 0
    events_without_geometry = 0
    events_with_multiple_geometry = 0
    invalid_coordinate_observations = 0
    invalid_geometry_observations = 0
    invalid_coordinate_event_ids: set[str] = set()
    invalid_geometry_event_ids: set[str] = set()
    missing_geometry_fields: Counter[str] = Counter()
    geometry_validation_errors: Counter[str] = Counter()
    geometry_validation_warnings: Counter[str] = Counter()
    valid_date_observations = 0
    missing_date_observations = 0
    invalid_date_observations = 0
    observation_dates: list[datetime] = []
    observation_date_strings: list[str] = []
    missing_event_fields: Counter[str] = Counter()

    event_ids: list[str] = []
    duplicate_id_counts: Counter[str] = Counter()
    title_pattern_match_count = 0
    polygon_ring_position_counts: Counter[int] = Counter()
    polygon_ring_counts: Counter[int] = Counter()
    polygon_closed_ring_count = 0
    polygon_rectangle_like_count = 0

    for event in events:
        if not isinstance(event, dict):
            continue
        title = event.get("title")
        if isinstance(title, str) and TITLE_PATTERN.match(title):
            title_pattern_match_count += 1
        event_id = event.get("id")
        if isinstance(event_id, str):
            event_ids.append(event_id)
        else:
            event_ids.append(f"<invalid:{type(event_id).__name__}>")

        for field in OFFICIAL_EVENT_FIELDS:
            if field not in event:
                missing_event_fields[field] += 1

        categories = event.get("categories")
        if isinstance(categories, list) and categories:
            events_with_category += 1
            if len(categories) > 1:
                events_with_multiple_categories += 1
            for category in categories:
                if isinstance(category, dict):
                    category_field_summary.append(category)
                    category_id = category.get("id")
                    category_memberships[str(category_id)] += 1
                    category_titles[str(category_id)] = category.get("title")

        sources = event.get("sources")
        if isinstance(sources, list):
            for source in sources:
                if isinstance(source, dict):
                    source_field_summary.append(source)

        geometries = event.get("geometry")
        if not isinstance(geometries, list) or not geometries:
            events_without_geometry += 1
            continue

        events_with_geometry += 1
        if len(geometries) > 1:
            events_with_multiple_geometry += 1

        event_types: set[str] = set()
        for geometry in geometries:
            geometry_observation_count += 1
            if not isinstance(geometry, dict):
                invalid_geometry_observations += 1
                if isinstance(event_id, str):
                    invalid_geometry_event_ids.add(event_id)
                continue

            geometry_field_summary.append(geometry)
            for field in OFFICIAL_GEOMETRY_FIELDS:
                if field not in geometry:
                    missing_geometry_fields[field] += 1

            geometry_type = geometry.get("type")
            if not isinstance(geometry_type, str):
                geometry_type = "<missing>"
            event_types.add(geometry_type)

            if geometry_type == "Polygon":
                rings = geometry.get("coordinates")
                if isinstance(rings, list) and rings:
                    polygon_ring_counts[len(rings)] += 1
                    outer = rings[0]
                    if isinstance(outer, list):
                        polygon_ring_position_counts[len(outer)] += 1
                        if outer and outer[0] == outer[-1]:
                            polygon_closed_ring_count += 1
                        longitudes = {
                            point[0]
                            for point in outer
                            if isinstance(point, (list, tuple)) and len(point) >= 2
                        }
                        latitudes = {
                            point[1]
                            for point in outer
                            if isinstance(point, (list, tuple)) and len(point) >= 2
                        }
                        if len(longitudes) == 2 and len(latitudes) == 2:
                            polygon_rectangle_like_count += 1

            validation = validate_geometry(geometry)
            if not validation.is_valid:
                invalid_geometry_observations += 1
                if isinstance(event_id, str):
                    invalid_geometry_event_ids.add(event_id)
                for error in validation.errors:
                    geometry_validation_errors[error.split(":")[0]] += 1
            for warning in validation.warnings:
                geometry_validation_warnings[warning.split(":")[0]] += 1

            if validation.errors:
                invalid_coordinate_observations += 1
                if isinstance(event_id, str):
                    invalid_coordinate_event_ids.add(event_id)

            date_value = geometry.get("date")
            if date_value is None:
                missing_date_observations += 1
            else:
                parsed_date = _parse_timestamp(date_value)
                if parsed_date is None:
                    invalid_date_observations += 1
                else:
                    valid_date_observations += 1
                    observation_dates.append(parsed_date)
                    observation_date_strings.append(str(date_value))

        for geometry_type in event_types:
            geometry_event_type_counts[geometry_type] += 1

    duplicate_id_counts = Counter(event_ids)
    duplicate_ids = {
        event_id: count
        for event_id, count in duplicate_id_counts.items()
        if count > 1
    }

    numeric_ids: list[int] = []
    for event_id in event_ids:
        if isinstance(event_id, str) and event_id.startswith("EONET_"):
            suffix = event_id.split("_", 1)[1]
            if suffix.isdigit():
                numeric_ids.append(int(suffix))

    inside_ids: set[str] = set()
    outside_ids: set[str] = set()
    no_geometry_ids: set[str] = set()
    wildfire_inside_ids: set[str] = set()
    for event in events:
        if not isinstance(event, dict):
            continue
        event_id = event.get("id")
        if not isinstance(event_id, str):
            continue
        geometries = event.get("geometry")
        if not isinstance(geometries, list) or not geometries:
            no_geometry_ids.add(event_id)
            continue
        if event_intersects_bbox(event, ALGERIA_BBOX):
            inside_ids.add(event_id)
            categories = event.get("categories")
            if isinstance(categories, list) and any(
                isinstance(category, dict) and category.get("id") == "wildfires"
                for category in categories
            ):
                wildfire_inside_ids.add(event_id)
        else:
            outside_ids.add(event_id)

    result.update(
        {
            "event_id_min": min(numeric_ids) if numeric_ids else None,
            "event_id_max": max(numeric_ids) if numeric_ids else None,
            "event_ids_sequential": bool(numeric_ids)
            and len(numeric_ids) == len(set(numeric_ids))
            and sorted(numeric_ids) == list(range(min(numeric_ids), max(numeric_ids) + 1)),
            "title_pattern_match_count": title_pattern_match_count,
            "polygon_ring_counts": dict(polygon_ring_counts),
            "polygon_ring_position_counts": dict(polygon_ring_position_counts),
            "polygon_closed_ring_count": polygon_closed_ring_count,
            "polygon_rectangle_like_count": polygon_rectangle_like_count,
            "duplicate_event_id_count": len(duplicate_ids),
            "duplicate_event_ids": duplicate_ids,
            "events_with_category": events_with_category,
            "events_with_multiple_categories": events_with_multiple_categories,
            "category_memberships": dict(category_memberships.most_common()),
            "category_titles": category_titles,
            "wildfire_event_count": category_memberships.get("wildfires", 0),
            "category_field_summary": _field_summary(category_field_summary),
            "source_field_summary": _field_summary(source_field_summary),
            "missing_event_fields": dict(missing_event_fields),
            "geometry_observation_count": geometry_observation_count,
            "geometry_type_counts": geometry_type_counts(events),
            "geometry_event_type_counts": dict(geometry_event_type_counts),
            "events_with_geometry": events_with_geometry,
            "events_without_geometry": events_without_geometry,
            "events_with_multiple_geometry_observations": events_with_multiple_geometry,
            "geometry_field_summary": _field_summary(geometry_field_summary),
            "missing_geometry_fields": dict(missing_geometry_fields),
            "invalid_coordinate_observations": invalid_coordinate_observations,
            "invalid_coordinate_event_ids": sorted(invalid_coordinate_event_ids),
            "invalid_geometry_observations": invalid_geometry_observations,
            "invalid_geometry_event_ids": sorted(invalid_geometry_event_ids),
            "geometry_validation_errors": dict(geometry_validation_errors),
            "geometry_validation_warnings": dict(geometry_validation_warnings),
            "valid_date_observations": valid_date_observations,
            "missing_date_observations": missing_date_observations,
            "invalid_date_observations": invalid_date_observations,
            "earliest_observation_date": (
                min(observation_dates).isoformat() if observation_dates else None
            ),
            "latest_observation_date": (
                max(observation_dates).isoformat() if observation_dates else None
            ),
            "earliest_observation_date_raw": (
                observation_date_strings[observation_dates.index(min(observation_dates))]
                if observation_dates
                else None
            ),
            "latest_observation_date_raw": (
                observation_date_strings[observation_dates.index(max(observation_dates))]
                if observation_dates
                else None
            ),
            "algeria_bbox": {
                "min_lon": ALGERIA_BBOX.min_lon,
                "min_lat": ALGERIA_BBOX.min_lat,
                "max_lon": ALGERIA_BBOX.max_lon,
                "max_lat": ALGERIA_BBOX.max_lat,
                "eonet_order": list(ALGERIA_BBOX.to_eonet_order()),
                "note": ALGERIA_BBOX_NOTE,
            },
            "inside_algeria_bbox_count": len(inside_ids),
            "outside_algeria_bbox_count": len(outside_ids),
            "no_usable_geometry_count": len(no_geometry_ids),
            "inside_outside_sum": len(inside_ids) + len(outside_ids) + len(no_geometry_ids),
            "wildfire_inside_algeria_bbox_count": len(wildfire_inside_ids),
        }
    )

    result["sample_event"] = events[0] if events else None
    return result


def print_human_report(result: dict[str, Any]) -> None:
    print("NASA EONET organizer dataset audit")
    print("=" * 78)
    print(f"File                 : {result['dataset_path']}")
    print(f"Size                 : {result['file_size_bytes']} bytes")
    print(f"SHA-256              : {result['sha256']}")
    print(f"JSON valid           : {result['json_valid']}")
    print(f"Top-level type       : {result['top_level_type']}")
    print(f"Top-level keys       : {result['top_level_keys']}")
    print(f"Missing top-level    : {result['missing_top_level_fields']}")
    print(f"Title                : {result['title']}")
    print(f"Event count          : {result['event_count']}")
    print()

    print("Event fields (present / missing):")
    for field, details in result.get("event_field_summary", {}).items():
        print(
            f"  {field:22s} present={details['present']:5d} "
            f"missing={details['missing']:5d} types={details['types']}"
        )

    print()
    print("Missing official event fields:")
    for field in OFFICIAL_EVENT_FIELDS:
        print(f"  {field:22s} missing={result['missing_event_fields'].get(field, 0)}")

    print()
    print("Category distribution (event memberships):")
    for category_id, count in result["category_memberships"].items():
        title = result["category_titles"].get(category_id)
        print(f"  {category_id:24s} {title!s:24s} {count}")
    print(f"  Wildfire events: {result['wildfire_event_count']}")
    print()

    print("Geometry:")
    print(f"  Observations          : {result['geometry_observation_count']}")
    print(f"  Observation types     : {result['geometry_type_counts']}")
    print(f"  Event types           : {result['geometry_event_type_counts']}")
    print(f"  Events with geometry  : {result['events_with_geometry']}")
    print(f"  Events w/o geometry   : {result['events_without_geometry']}")
    print(
        "  Multiple observations : "
        f"{result['events_with_multiple_geometry_observations']}"
    )
    print(f"  Missing geom fields   : {result['missing_geometry_fields']}")
    print()

    print("Data quality:")
    print(f"  Duplicate event IDs       : {result['duplicate_event_id_count']}")
    print(f"  Invalid coord observations: {result['invalid_coordinate_observations']}")
    print(f"  Invalid geometry obs      : {result['invalid_geometry_observations']}")
    print(f"  Geometry errors           : {result['geometry_validation_errors']}")
    print(f"  Geometry warnings         : {result['geometry_validation_warnings']}")
    print(f"  Missing dates             : {result['missing_date_observations']}")
    print(f"  Invalid dates             : {result['invalid_date_observations']}")
    print()

    print("Temporal coverage:")
    print(f"  Earliest observation : {result['earliest_observation_date']}")
    print(f"  Latest observation   : {result['latest_observation_date']}")
    print()

    print("Algeria initial bounding-box filter:")
    print(f"  BBOX (min/max)        : {result['algeria_bbox']}")
    print(f"  Inside bbox           : {result['inside_algeria_bbox_count']}")
    print(f"  Outside bbox          : {result['outside_algeria_bbox_count']}")
    print(f"  No usable geometry    : {result['no_usable_geometry_count']}")
    print(f"  Wildfires inside bbox : {result['wildfire_inside_algeria_bbox_count']}")
    print()
    print("Evidence about provenance:")
    print(f"  EONET numeric ID range : {result['event_id_min']} .. {result['event_id_max']}")
    print(f"  IDs sequential         : {result['event_ids_sequential']}")
    print(
        "  Titles matching pattern: "
        f"{result['title_pattern_match_count']} / {result['event_count']}"
    )
    print(f"  Polygon ring counts    : {result['polygon_ring_counts']}")
    print(f"  Polygon ring positions : {result['polygon_ring_position_counts']}")
    print(f"  Closed polygon rings   : {result['polygon_closed_ring_count']}")
    print(
        "  Rectangle-like polygons: "
        f"{result['polygon_rectangle_like_count']} / "
        f"{result['geometry_type_counts'].get('Polygon', 0)}"
    )
    print(f"  Sample event           : {json.dumps(result['sample_event'])[:500]}")
    print()
    print("NOTE: A bounding-box match is not proof of intersection with Algeria's")
    print("exact national boundary. No verified national boundary dataset was found.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dataset",
        type=Path,
        default=DEFAULT_DATASET,
        help="Path to the organizer EONET dataset (read-only).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print the full audit result as JSON instead of a human report.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional path to also write the JSON audit result.",
    )
    args = parser.parse_args()

    dataset = args.dataset
    if not dataset.exists():
        print(f"ERROR: dataset not found: {dataset}", file=sys.stderr)
        return 1

    result = audit(dataset)
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print_human_report(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
