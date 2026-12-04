#!/usr/bin/env python3
"""Validate and normalise ECMWF ERA5 GRIB weather files.

The script reads raw ERA5 GRIB files from
``data/01_RAW_DATA/04_WEATHER/ERA5/<period>/``, validates the grid and hourly
time axis, converts temperature to Celsius, derives wind speed/direction and
converts precipitation to millimetres. It writes a deterministic gzip CSV plus
JSON metadata under ``data/02_PROCESSED_DATA/WEATHER/ERA5/<period>/``.

Usage (from the repository root):
    python scripts/ingest_era5_grib.py --all
    python scripts/ingest_era5_grib.py --input path/to/data.grib
    python scripts/ingest_era5_grib.py --period 2025-08
    python scripts/ingest_era5_grib.py --input data.grib --limit 24
    python scripts/ingest_era5_grib.py --period 2025-08 --force

ERA5 is a historical reanalysis, not a live feed or a future forecast.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from intelligence.era5 import (  # noqa: E402
    Era5IngestionService,
    normalise_period,
)
from intelligence.era5.exceptions import Era5Error  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Validate and normalise raw ERA5 GRIB weather fields into a "
            "processed hourly table."
        )
    )
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument(
        "--all",
        action="store_true",
        help="Ingest every raw GRIB file (default).",
    )
    selection.add_argument(
        "--input",
        type=Path,
        default=None,
        help="Explicit raw GRIB file.",
    )
    parser.add_argument(
        "--period",
        default=None,
        help="Period to ingest, as YYYY-MM (also filters discovered files).",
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
        help="Read only the first N hourly timesteps (quick check).",
    )
    return parser


def _print_result(result: object) -> None:
    status = "SKIPPED (already current)" if result.skipped else "WROTE"
    print(f"\n[{result.period}] {status}")
    print(f"  raw file            : {result.raw_path}")
    print(f"  timesteps           : {result.timesteps:,}")
    print(f"  rows written        : {result.rows_written:,}")
    print(f"  source variables    : {', '.join(result.variables)}")
    if result.processed_path:
        print(f"  normalised output   : {result.processed_path}")
    if result.metadata_path:
        print(f"  metadata            : {result.metadata_path}")


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    if args.limit is not None and args.limit <= 0:
        parser.error("--limit must be a positive number of timesteps")

    period = None
    if args.period:
        try:
            period = normalise_period(args.period)
        except ValueError as exc:
            parser.error(str(exc))

    service = Era5IngestionService()
    print("ERA5 GRIB weather ingestion")
    print("=" * 78)
    print("DATA TYPE: HISTORICAL REANALYSIS - NOT A LIVE FEED OR FORECAST")
    print("=" * 78)

    try:
        if args.input is not None:
            results = [
                service.ingest(
                    raw_path=args.input,
                    period=period,
                    force=args.force,
                    limit=args.limit,
                )
            ]
        elif period is not None:
            results = [
                service.ingest(
                    period=period,
                    force=args.force,
                    limit=args.limit,
                )
            ]
        else:
            results = service.ingest_all(force=args.force, limit=args.limit)
    except (Era5Error, FileNotFoundError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    for result in results:
        _print_result(result)

    print("\n" + "-" * 78)
    print(f"Datasets processed : {len(results)}")
    print(f"Rows written       : {sum(item.rows_written for item in results):,}")
    print(
        "\nERA5 is a gridded reanalysis. A cell is an area average, not a "
        "weather-station measurement, and the data is not a forecast."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
