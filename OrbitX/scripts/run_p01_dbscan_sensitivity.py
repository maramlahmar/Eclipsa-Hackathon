#!/usr/bin/env python3
"""Run P01 FireFingerprint DBSCAN sensitivity experiment (Phase 2).

Reads immutable organizer/normalized inputs, reuses Phase 1 validation, and
writes experiment outputs under
data/03_MODULE_DATA/P01_FIREFINGERPRINT/experiments/DBSCAN_SENSITIVITY/.

This script does not modify raw or normalized organizer files.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from intelligence.fire.clustering import (  # noqa: E402
    DEFAULT_EPS_KM,
    DEFAULT_MIN_SAMPLES,
    DEFAULT_TEMPORAL_WINDOWS_HOURS,
    EARTH_RADIUS_KM,
    run_dbscan_sensitivity,
)
from intelligence.fire.organizer import ALGERIA_REFERENCE_BBOX  # noqa: E402

ORGANIZER_RAW = (
    REPO_ROOT
    / "data"
    / "01_RAW_DATA"
    / "08_ORGANIZER_DATA"
    / "TRACK2_EARTHWATCH"
    / "firms_thermal_detections_15000.csv"
)
ORGANIZER_PROCESSED = (
    REPO_ROOT / "data" / "02_PROCESSED_DATA" / "ORGANIZER" / "TRACK2_EARTHWATCH"
)
DEFAULT_NORMALIZED = ORGANIZER_PROCESSED / "firms_thermal_detections_normalized.csv"
DEFAULT_REJECTED = ORGANIZER_PROCESSED / "firms_thermal_detections_rejected.csv"
DEFAULT_METADATA = ORGANIZER_PROCESSED / "firms_thermal_detections_metadata.json"
DEFAULT_OUTPUT_DIR = (
    REPO_ROOT
    / "data"
    / "03_MODULE_DATA"
    / "P01_FIREFINGERPRINT"
    / "experiments"
    / "DBSCAN_SENSITIVITY"
)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--normalized", type=Path, default=DEFAULT_NORMALIZED)
    parser.add_argument("--rejected", type=Path, default=DEFAULT_REJECTED)
    parser.add_argument("--metadata", type=Path, default=DEFAULT_METADATA)
    parser.add_argument("--raw", type=Path, default=ORGANIZER_RAW)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--no-reference-bbox", action="store_true")
    parser.add_argument("--earth-radius-km", type=float, default=EARTH_RADIUS_KM)
    parser.add_argument("--log-level", default="INFO", choices=("DEBUG", "INFO", "WARNING", "ERROR"))
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    reference_bbox = None if args.no_reference_bbox else ALGERIA_REFERENCE_BBOX
    result = run_dbscan_sensitivity(
        normalized_path=args.normalized,
        output_dir=args.output_dir,
        rejected_path=args.rejected,
        metadata_path=args.metadata,
        raw_path=args.raw,
        reference_bbox=reference_bbox,
        eps_km_values=DEFAULT_EPS_KM,
        min_samples_values=DEFAULT_MIN_SAMPLES,
        temporal_window_hours_values=DEFAULT_TEMPORAL_WINDOWS_HOURS,
        earth_radius_km=args.earth_radius_km,
    )

    report = {
        "config_count": result["config_count"],
        "assignment_count": result["assignment_count"],
        "observation_counts": result["observation_counts"],
        "output_paths": result["output_paths"],
        "validation_status_counts": result["validation_summary"]["totals"]["status_counts"],
        "warnings": result["validation_summary"].get("warnings", []),
    }
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
