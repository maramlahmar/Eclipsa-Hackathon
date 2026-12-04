#!/usr/bin/env python3
"""Validate and normalise the NASA FIRMS archive CSVs.

The script reads the raw MODIS/VIIRS archive files from
``data/01_RAW_DATA/01_NASA_FIRMS/<product>/``, rejects invalid rows, normalises
confidence and timestamps, and writes deterministic gzip CSV outputs plus JSON
metadata under ``data/02_PROCESSED_DATA/SATELLITE/NASA_FIRMS/<product>/``.

Usage (from the repository root):
    python scripts/ingest_nasa_firms.py --all
    python scripts/ingest_nasa_firms.py --product MODIS
    python scripts/ingest_nasa_firms.py --product VIIRS_SNPP --force
    python scripts/ingest_nasa_firms.py --product MODIS --limit 1000

FIRMS detections are satellite thermal anomalies, not confirmed wildfires.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from intelligence.fire import FirmsIngestionService, FireProduct  # noqa: E402
from intelligence.fire.exceptions import FirmsError  # noqa: E402
from intelligence.fire.settings import PRODUCT_SPECS  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Validate and normalise raw NASA FIRMS archive CSVs into processed "
            "fire detections."
        )
    )
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument(
        "--all",
        action="store_true",
        help="Ingest every product that has a raw CSV (default).",
    )
    selection.add_argument(
        "--product",
        choices=sorted(PRODUCT_SPECS),
        help="Ingest one FIRMS product.",
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=None,
        help="Explicit raw CSV path (only valid with --product).",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Recompute even when the processed output is already current.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Read only the first N rows (useful for a quick check).",
    )
    return parser


def _print_result(result: object) -> None:
    status = "SKIPPED (already current)" if result.skipped else "WROTE"
    print(f"\n[{result.product.value}] {status}")
    print(f"  raw file            : {result.raw_path}")
    print(f"  rows read           : {result.rows_read:,}")
    print(f"  rows written        : {result.rows_written:,}")
    print(f"  rows rejected       : {result.rows_rejected:,}")
    print(f"  duplicates removed  : {result.duplicates_removed:,}")
    if result.processed_path:
        print(f"  normalised output   : {result.processed_path}")
    if result.metadata_path:
        print(f"  metadata            : {result.metadata_path}")


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    if args.input is not None and args.product is None:
        parser.error("--input requires --product")
    if args.limit is not None and args.limit <= 0:
        parser.error("--limit must be a positive integer")

    service = FirmsIngestionService()
    print("NASA FIRMS fire-detection ingestion")
    print("=" * 78)
    print(
        "DATA TYPE: SATELLITE THERMAL-ANOMALY DETECTIONS - "
        "NOT CONFIRMED WILDFIRES"
    )
    print("=" * 78)

    try:
        if args.product:
            results = [
                service.ingest_product(
                    args.product,
                    raw_path=args.input,
                    force=args.force,
                    limit=args.limit,
                )
            ]
        else:
            results = service.ingest_all(force=args.force, limit=args.limit)
    except FirmsError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    for result in results:
        _print_result(result)

    total_written = sum(result.rows_written for result in results)
    total_rejected = sum(result.rows_rejected for result in results)
    print("\n" + "-" * 78)
    print(f"Products processed : {len(results)}")
    print(f"Detections written : {total_written:,}")
    print(f"Rows rejected      : {total_rejected:,}")
    print(
        "\nConfidence note: MODIS is 0-100; VIIRS is l/n/h. The VIIRS numeric "
        "score is an ordinal mapping, not a probability."
    )
    print(
        "A thermal detection is not a wildfire; P01 must cluster and assess it."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
