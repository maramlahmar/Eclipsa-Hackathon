#!/usr/bin/env python3
"""Retrieve and display real NASA POWER historical hourly weather.

Example coordinates requested by the task:
    latitude  36.720566
    longitude 3.029026

The script calls the live API, prints the available hourly values and stores
both the original JSON response and the normalised output using the project
data conventions.  NASA POWER is historical/reanalysis data: the output is
NOT a future forecast and NOT live current weather.

Usage (from the repository root):
    python scripts/fetch_nasa_power_weather.py
    python scripts/fetch_nasa_power_weather.py --start 2024-01-01 --end 2024-01-02
    python scripts/fetch_nasa_power_weather.py --latitude 34.0 --longitude 2.0 \
        --start 2023-07-01 --end 2023-07-03
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from intelligence.weather import NasaPowerWeatherService  # noqa: E402
from intelligence.weather.exceptions import NasaPowerError  # noqa: E402

DEFAULT_LATITUDE = 36.720566
DEFAULT_LONGITUDE = 3.029026


def parse_date(value: str) -> date:
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"invalid date {value!r}; expected YYYY-MM-DD"
        ) from exc


def default_period() -> tuple[date, date]:
    """Use a safe recent window, allowing for the 2-3 day processing delay."""

    today_utc = datetime.now(timezone.utc).date()
    end = today_utc - timedelta(days=4)
    start = end - timedelta(days=1)
    return start, end


def resolve_period(args: argparse.Namespace) -> tuple[date, date]:
    if args.start is not None and args.end is not None:
        return args.start, args.end
    if args.start is not None:
        return args.start, args.start
    if args.end is not None:
        return args.end - timedelta(days=1), args.end
    return default_period()


def format_value(value: float | None, width: int = 10) -> str:
    if value is None:
        return "null".rjust(width)
    return f"{value:.2f}".rjust(width)


async def main_async(args: argparse.Namespace) -> int:
    start, end = resolve_period(args)
    service = NasaPowerWeatherService()

    print("NASA POWER hourly weather retrieval")
    print("=" * 88)
    print(
        "DATA TYPE: HISTORICAL / REANALYSIS ESTIMATE - "
        "NOT A FORECAST AND NOT LIVE CURRENT WEATHER"
    )
    print("=" * 88)
    print(f"Requested coordinates : latitude={args.latitude}, longitude={args.longitude}")
    print(f"Requested period (UTC): {start.isoformat()} to {end.isoformat()} (inclusive)")
    print("Endpoint              : NASA POWER hourly point API")
    print()

    try:
        series = await service.get_hourly_weather(
            latitude=args.latitude,
            longitude=args.longitude,
            start=start,
            end=end,
        )
    except NasaPowerError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(f"Retrieved at (UTC)    : {series.retrieval.retrieved_at_utc.isoformat()}")
    print(f"Data classification   : {series.data_classification.value}")
    print(f"Future forecast?      : NO (NASA POWER does not provide forecasts)")
    print(f"Observations returned : {series.observation_count}")
    print(
        "Latest available hour : "
        + (
            series.latest_available_observation_at_utc.isoformat()
            if series.latest_available_observation_at_utc
            else "none"
        )
    )
    print(f"API version           : {series.source.api_version}")
    print(f"NASA sources          : {', '.join(series.source.data_sources)}")
    print(f"Missing-value counts  : {series.missing_value_counts}")
    print()
    print("Processing delay note:")
    print(f"  {series.source.processing_latency}")
    print()
    print("Data nature note:")
    print(f"  {series.source.data_nature}")
    print()
    print("Hourly observations (UTC; null means missing/unknown):")
    print(
        f"{'timestamp':<20}"
        f"{'T2M degC':>10}"
        f"{'RH2M %':>10}"
        f"{'WS10M m/s':>12}"
        f"{'WD10M deg':>12}"
        f"{'PRECTOTCORR mm/h':>20}"
    )
    print("-" * 88)
    for observation in series.observations:
        print(
            f"{observation.timestamp_utc.isoformat():<20}"
            f"{format_value(observation.temperature_c)}"
            f"{format_value(observation.relative_humidity_percent)}"
            f"{format_value(observation.wind_speed_ms, 12)}"
            f"{format_value(observation.wind_direction_degrees, 12)}"
            f"{format_value(observation.precipitation_mm_per_hour, 20)}"
        )

    print()
    if series.raw_response_reference is not None:
        print(
            "Raw response saved     : "
            f"{series.raw_response_reference.path} "
            f"(sha256={series.raw_response_reference.sha256[:12]}...)"
        )
    if series.processed_output_reference is not None:
        print(
            "Normalised output saved: "
            f"{series.processed_output_reference.path} "
            f"(sha256={series.processed_output_reference.sha256[:12]}...)"
        )
    print()
    print(
        "IMPORTANT: These are historical modelled/reanalysis estimates. "
        "They are not a forecast, not live telemetry, and not a local "
        "weather-station measurement."
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Fetch NASA POWER historical hourly weather for arbitrary coordinates."
        )
    )
    parser.add_argument(
        "--latitude",
        type=float,
        default=DEFAULT_LATITUDE,
        help=f"Latitude in decimal degrees (default: {DEFAULT_LATITUDE}).",
    )
    parser.add_argument(
        "--longitude",
        type=float,
        default=DEFAULT_LONGITUDE,
        help=f"Longitude in decimal degrees (default: {DEFAULT_LONGITUDE}).",
    )
    parser.add_argument(
        "--start",
        type=parse_date,
        default=None,
        help="First UTC date, YYYY-MM-DD. Default: about 5 days ago.",
    )
    parser.add_argument(
        "--end",
        type=parse_date,
        default=None,
        help="Last UTC date, YYYY-MM-DD. Default: about 4 days ago.",
    )
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return asyncio.run(main_async(args))


if __name__ == "__main__":
    raise SystemExit(main())
