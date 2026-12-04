#!/usr/bin/env python3
"""Live NASA EONET v3 integration test for VIGIFEU DZ.

This script contacts the real public NASA EONET API, runs the requested
connectivity/category/open-wildfire/Algeria/historical/storage checks and saves
the resulting raw and normalized snapshots using the project data conventions.

EONET is a curated natural-event catalogue, not a thermal detection feed. An
open EONET event is not proof that a fire is actively burning at the current
moment. Algeria checks use the requested bounding box, not an exact national
boundary.

Usage (from the OrbitX repository root):
    python scripts/fetch_nasa_eonet.py
    python scripts/fetch_nasa_eonet.py --start 2026-11-01 --end 2026-12-04
    python scripts/fetch_nasa_eonet.py --limit 50
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from intelligence.eonet import ALGERIA_BBOX, EonetService  # noqa: E402
from intelligence.eonet.exceptions import EonetError  # noqa: E402
from intelligence.eonet.schemas import NormalizedEvent  # noqa: E402

DEFAULT_HISTORY_DAYS = 30


def parse_date(value: str) -> date:
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"invalid date {value!r}; expected YYYY-MM-DD"
        ) from exc


def positive_int(value: str) -> int:
    try:
        result = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected a positive integer") from exc
    if result < 1:
        raise argparse.ArgumentTypeError("expected a positive integer")
    return result


def latest_geometry_date(event: NormalizedEvent) -> str:
    dates: list[datetime] = []
    for geometry in event.geometry:
        if not geometry.date:
            continue
        try:
            parsed = datetime.fromisoformat(geometry.date.replace("Z", "+00:00"))
        except ValueError:
            continue
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        dates.append(parsed.astimezone(timezone.utc))
    if not dates:
        return "none"
    return max(dates).isoformat()


def print_event_rows(events: list[NormalizedEvent], limit: int = 5) -> None:
    if not events:
        print("  (0 events returned; no example records are fabricated)")
        return
    print(
        f"  {'event_id':<16} {'status':<8} {'latest_geometry':<26} "
        f"{'categories':<22} title"
    )
    for event in events[:limit]:
        categories = ",".join(
            category.id or "?" for category in event.categories
        )
        print(
            f"  {event.event_id:<16} {event.status:<8} "
            f"{latest_geometry_date(event):<26} {categories:<22} "
            f"{event.title or ''}"
        )
    if len(events) > limit:
        print(f"  ... {len(events) - limit} more event(s) not printed")


def print_storage(title: str, result: Any) -> None:
    print(f"{title}:")
    print(f"  Raw response       : {result.raw_response_file.path}")
    if hasattr(result, "normalized_file"):
        print(f"  Normalized snapshot: {result.normalized_file.path}")
        print(f"  Retrieval metadata : {result.retrieval_metadata_file.path}")
        print(f"  Sync state         : {result.sync_state_file.path}")
    else:
        print(f"  Retrieval metadata : {result.retrieval_metadata_file.path}")


def verify_paths(root: Path, result: Any) -> bool:
    paths = [
        result.raw_response_file.path,
        result.retrieval_metadata_file.path,
    ]
    if hasattr(result, "normalized_file"):
        paths.append(result.normalized_file.path)
        paths.append(result.sync_state_file.path)
    missing = [path for path in paths if not (root / path).exists()]
    for path in paths:
        status = "OK" if (root / path).exists() else "MISSING"
        print(f"  [{status}] {path}")
    return not missing


async def main_async(args: argparse.Namespace) -> int:
    service = EonetService()
    data_root = service.config.data_root

    print("=" * 100)
    print("NASA EONET v3 live integration test")
    print("=" * 100)
    print(f"API base URL : {service.config.base_url}")
    print(f"Data root    : {data_root}")
    print("API key      : not required")
    print(
        "Data nature  : curated natural-event catalogue; open status is not "
        "proof of active burning."
    )
    print()

    try:
        # ------------------------------------------------------------------
        # Test 1 - API connectivity and categories
        # ------------------------------------------------------------------
        print("TEST 1 - API connectivity: GET /categories")
        categories_result = await service.fetch_categories()
        print(f"  Categories returned: {len(categories_result.categories)}")
        for category in categories_result.categories:
            print(f"    - {category.id}: {category.title}")
        print_storage("  Categories storage", categories_result)
        print()

        # ------------------------------------------------------------------
        # Test 2 - Open wildfires
        # ------------------------------------------------------------------
        print("TEST 2 - Open wildfires: GET /events?category=wildfires&status=open")
        open_result = await service.fetch_wildfires_open(limit=args.limit)
        print(f"  Events returned by API : {open_result.collection.api_event_count}")
        print(f"  Normalized events      : {open_result.collection.event_count}")
        print(
            "  New / updated / same   : "
            f"{len(open_result.sync_summary.new_event_ids)} / "
            f"{len(open_result.sync_summary.updated_event_ids)} / "
            f"{len(open_result.sync_summary.unchanged_event_ids)}"
        )
        print_event_rows(open_result.collection.events)
        print_storage("  Open wildfire storage", open_result)
        print()

        # ------------------------------------------------------------------
        # Test 3 - Algeria bounding box
        # ------------------------------------------------------------------
        print("TEST 3 - Algeria wildfire bounding box")
        print(f"  EONET bbox order       : {ALGERIA_BBOX.to_api_value()}")
        print(
            "  BBOX (min_lon,min_lat,max_lon,max_lat): "
            f"{ALGERIA_BBOX.min_lon},{ALGERIA_BBOX.min_lat},"
            f"{ALGERIA_BBOX.max_lon},{ALGERIA_BBOX.max_lat}"
        )
        algeria_result = await service.fetch_algeria_wildfires(
            status="all",
            limit=args.limit,
        )
        print(
            "  Events returned by API : "
            f"{algeria_result.collection.api_event_count}"
        )
        print(
            "  Retained by local filter: "
            f"{algeria_result.collection.local_event_count}"
        )
        print(
            "  Filtered out locally    : "
            f"{algeria_result.collection.local_filtered_out_count}"
        )
        print("  Exact national boundary : NOT implemented")
        print(
            "  Note: A bounding-box match is not proof of intersection with "
            "Algeria's exact national boundary."
        )
        print_event_rows(algeria_result.collection.events)
        print_storage("  Algeria wildfire storage", algeria_result)
        print()

        # ------------------------------------------------------------------
        # Test 4 - Historical retrieval
        # ------------------------------------------------------------------
        today = datetime.now(timezone.utc).date()
        end = args.end or today
        start = args.start or (end - timedelta(days=DEFAULT_HISTORY_DAYS))
        if end < start:
            print("ERROR: --end must be on or after --start", file=sys.stderr)
            return 2

        print(
            "TEST 4 - Historical wildfire retrieval: "
            f"{start.isoformat()} to {end.isoformat()}"
        )
        history_result = await service.fetch_wildfires_date_range(
            start,
            end,
            status="all",
            limit=args.limit,
        )
        print(f"  Events returned by API : {history_result.collection.api_event_count}")
        print(f"  Normalized events      : {history_result.collection.event_count}")
        print_event_rows(history_result.collection.events)
        print_storage("  Historical wildfire storage", history_result)
        print()

        # ------------------------------------------------------------------
        # Test 5 - Storage verification
        # ------------------------------------------------------------------
        print("TEST 5 - Storage verification")
        all_valid = True
        all_valid &= verify_paths(data_root, categories_result)
        all_valid &= verify_paths(data_root, open_result)
        all_valid &= verify_paths(data_root, algeria_result)
        all_valid &= verify_paths(data_root, history_result)
        print()
        print(f"  Sync state exists: {(data_root / open_result.sync_state_file.path).exists()}")
        print(f"  All expected files exist: {all_valid}")
        print()

        print("LIVE TEST COMPLETE")
        print(
            "Reminder: EONET is contextual information. It is not a FIRMS "
            "thermal detection and must not be merged automatically with a "
            "FIRMS incident."
        )
        return 0 if all_valid else 1
    except EonetError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Run live NASA EONET v3 connectivity, wildfire, Algeria, historical "
            "and storage checks."
        )
    )
    parser.add_argument(
        "--start",
        type=parse_date,
        default=None,
        help=(
            "First historical date (YYYY-MM-DD). Default: 30 days before --end "
            "or today."
        ),
    )
    parser.add_argument(
        "--end",
        type=parse_date,
        default=None,
        help="Last historical date (YYYY-MM-DD). Default: today UTC.",
    )
    parser.add_argument(
        "--limit",
        type=positive_int,
        default=None,
        help="Optional API result limit. Default: no limit.",
    )
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return asyncio.run(main_async(args))


if __name__ == "__main__":
    raise SystemExit(main())
