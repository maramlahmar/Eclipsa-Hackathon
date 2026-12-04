#!/usr/bin/env python3
"""Validate organizer FIRMS thermal detections for P01 FireFingerprint.

The script reads the immutable raw file, the organizer normalized/rejected
files and the organizer metadata, then writes a structured validation report
under ``data/03_MODULE_DATA/P01_FIREFINGERPRINT/``. It never modifies the
organizer inputs and does not perform clustering.

Usage (from the repository root):
    python scripts/validate_p01_thermal.py
    python scripts/validate_p01_thermal.py --no-reference-bbox
    python scripts/validate_p01_thermal.py --fail-on-invalid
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

from intelligence.fire.organizer import (  # noqa: E402
    ALGERIA_REFERENCE_BBOX,
    OrganizerFirmsValidator,
    write_validation_outputs,
)

ORGANIZER_RAW = (
    REPO_ROOT
    / "data"
    / "01_RAW_DATA"
    / "08_ORGANIZER_DATA"
    / "TRACK2_EARTHWATCH"
    / "firms_thermal_detections_15000.csv"
)
ORGANIZER_PROCESSED = (
    REPO_ROOT
    / "data"
    / "02_PROCESSED_DATA"
    / "ORGANIZER"
    / "TRACK2_EARTHWATCH"
)
DEFAULT_NORMALIZED = ORGANIZER_PROCESSED / "firms_thermal_detections_normalized.csv"
DEFAULT_REJECTED = ORGANIZER_PROCESSED / "firms_thermal_detections_rejected.csv"
DEFAULT_METADATA = ORGANIZER_PROCESSED / "firms_thermal_detections_metadata.json"
DEFAULT_OUTPUT_DIR = (
    REPO_ROOT / "data" / "03_MODULE_DATA" / "P01_FIREFINGERPRINT"
)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--normalized",
        type=Path,
        default=DEFAULT_NORMALIZED,
        help="Organizer normalized CSV (read-only).",
    )
    parser.add_argument(
        "--rejected",
        type=Path,
        default=DEFAULT_REJECTED,
        help="Organizer rejected CSV (read-only).",
    )
    parser.add_argument(
        "--metadata",
        type=Path,
        default=DEFAULT_METADATA,
        help="Organizer metadata JSON (read-only).",
    )
    parser.add_argument(
        "--raw",
        type=Path,
        default=ORGANIZER_RAW,
        help="Immutable organizer raw CSV for traceability checks (read-only).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Directory for the validation summary and issue ledger.",
    )
    parser.add_argument(
        "--no-reference-bbox",
        action="store_true",
        help="Do not flag observations outside the approximate Algeria bbox.",
    )
    parser.add_argument(
        "--fail-on-invalid",
        action="store_true",
        help="Exit non-zero when any normalized row is hard-invalid.",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=("DEBUG", "INFO", "WARNING", "ERROR"),
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    reference_bbox = None if args.no_reference_bbox else ALGERIA_REFERENCE_BBOX
    validator = OrganizerFirmsValidator(reference_bbox=reference_bbox)
    result = validator.validate_paths(
        args.normalized,
        rejected_path=args.rejected,
        metadata_path=args.metadata,
        raw_path=args.raw,
    )
    outputs = write_validation_outputs(result, args.output_dir)

    totals = result.summary["totals"]
    status_counts = totals["status_counts"]
    report = {
        "summary": outputs["summary"],
        "issues": outputs["issues"],
        "duplicate_groups": outputs["duplicate_groups"],
        "status_counts": status_counts,
        "normalized_hard_issue_counts": totals[
            "normalized_hard_issue_counts"
        ],
        "normalized_investigation_issue_counts": totals[
            "normalized_investigation_issue_counts"
        ],
        "traceability": result.summary["traceability"],
        "metadata_consistent": result.summary["metadata_check"]["consistent"],
        "warnings": result.summary["warnings"],
    }
    print(json.dumps(report, indent=2, ensure_ascii=False))

    if args.fail_on_invalid and status_counts.get("invalid", 0):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
