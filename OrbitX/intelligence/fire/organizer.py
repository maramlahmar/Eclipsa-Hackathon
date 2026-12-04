"""Validate organizer FIRMS thermal detections for P01 FireFingerprint.

This module is intentionally read-only with respect to the organizer data. It
loads the normalized organizer CSV, applies the data-contract checks, and adds a
validation status to every row without dropping or rewriting any observation.

The validation has two severities:

* ``hard`` issues make a row ``invalid``. They describe a broken contract:
  missing required values, non-numeric coordinates, out-of-range coordinates,
  unparseable timestamps, unparseable or non-finite FRP, invalid confidence
  codes, invalid booleans and broken traceability.
* ``investigation`` issues keep a row usable but flag it for human review:
  missing FRP, negative FRP, missing confidence, missing/unknown satellite,
  missing day/night, duplicate identifiers and coordinates outside the
  approximate Algeria reference box.

The separate organizer rejected file is validated with the same checks and is
always labeled ``rejected``. This preserves the organizer's quarantine decision
while still exposing the exact reasons.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import tempfile
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from .exceptions import EmptyRawFileError, MissingColumnsError
from .storage import sha256_file

LOGGER = logging.getLogger(__name__)

#: Columns defined by ``DATA_CONTRACTS.md`` for organizer FIRMS detections.
ORGANIZER_COLUMNS: tuple[str, ...] = (
    "detection_id",
    "acq_datetime_utc",
    "acq_time_raw",
    "latitude",
    "longitude",
    "frp_mw",
    "confidence_raw",
    "confidence_class",
    "confidence_score",
    "satellite",
    "daynight",
    "source_file",
    "source_row_number",
    "is_valid",
    "quality_flags",
)

ORGANIZER_COLUMN_TYPES: dict[str, str] = {
    "detection_id": "string",
    "acq_datetime_utc": "ISO 8601 UTC string",
    "acq_time_raw": "string",
    "latitude": "float",
    "longitude": "float",
    "frp_mw": "float | null",
    "confidence_raw": "string | null",
    "confidence_class": "enum low|nominal|high|unknown",
    "confidence_score": "integer 0-100 | null",
    "satellite": "string | null",
    "daynight": "D | N | null",
    "source_file": "string",
    "source_row_number": "integer >= 2",
    "is_valid": "boolean",
    "quality_flags": "JSON array string",
}

VALID_CONFIDENCE_CLASSES: tuple[str, ...] = ("low", "nominal", "high", "unknown")
VALID_DAYNIGHT: tuple[str, ...] = ("D", "N")
VALID_BOOLEAN_TEXT: tuple[str, ...] = ("true", "false", "1", "0")

#: The project uses this approximate Algeria bounding box for geospatial sanity
#: checks. It is deliberately not an official national boundary.
ALGERIA_REFERENCE_BBOX: tuple[float, float, float, float] = (
    -8.75,
    18.90,
    12.05,
    37.15,
)
ALGERIA_REFERENCE_BBOX_NOTE = (
    "The Algeria reference bbox is an approximate spatial sanity check only. "
    "It is not an official national boundary, and points outside it are kept "
    "as investigation-required observations."
)

STATUS_VALID = "valid"
STATUS_INVESTIGATION = "investigation_required"
STATUS_INVALID = "invalid"
STATUS_REJECTED = "rejected"
STATUS_ORDER: tuple[str, ...] = (
    STATUS_VALID,
    STATUS_INVESTIGATION,
    STATUS_INVALID,
    STATUS_REJECTED,
)

SEVERITY_HARD = "hard"
SEVERITY_INVESTIGATION = "investigation"

#: Maps organizer quality flags to validation severity. Unknown flags are kept
#: as investigation findings so a future normalizer flag is never invisible.
QUALITY_FLAG_SEVERITY: dict[str, str] = {
    "confidence_missing": SEVERITY_INVESTIGATION,
    "negative_frp": SEVERITY_INVESTIGATION,
    "frp_nonfinite": SEVERITY_HARD,
    "frp_unparseable": SEVERITY_HARD,
    "invalid_coordinates": SEVERITY_HARD,
    "latitude_out_of_range": SEVERITY_HARD,
    "longitude_out_of_range": SEVERITY_HARD,
    "timestamp_unparseable": SEVERITY_HARD,
}

_TIMESTAMP_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
_PAYLOAD_COLUMNS: tuple[str, ...] = tuple(
    column for column in ORGANIZER_COLUMNS if column != "source_row_number"
)


@dataclass(slots=True)
class ValidatedFrame:
    """One validated source file with row-level findings."""

    name: str
    path: Path
    source_columns: tuple[str, ...]
    frame: pd.DataFrame
    hard_issues: list[tuple[str, ...]]
    investigation_issues: list[tuple[str, ...]]
    parsed_quality_flags: list[tuple[str, ...]]


@dataclass(slots=True)
class OrganizerValidationResult:
    """Validated organizer files plus the machine-readable report."""

    summary: dict[str, object]
    validated: dict[str, ValidatedFrame]
    issues: pd.DataFrame
    duplicate_groups: pd.DataFrame


def _text(frame: pd.DataFrame, column: str) -> pd.Series:
    return frame[column].astype(str).str.strip()


def _finite(series: pd.Series) -> pd.Series:
    return pd.Series(
        np.isfinite(series.to_numpy(dtype=float)),
        index=series.index,
        dtype=bool,
    )


def _iso_z(value: object) -> str | None:
    if value is None or pd.isna(value):
        return None
    if isinstance(value, pd.Timestamp):
        value = value.to_pydatetime()
    if not isinstance(value, datetime):
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _optional_float(value: object) -> float | None:
    if value is None or pd.isna(value):
        return None
    return float(value)


def _optional_int(value: object) -> int | None:
    if value is None or pd.isna(value):
        return None
    return int(value)


class OrganizerFirmsValidator:
    """Validate the organizer FIRMS normalized and rejected CSV files."""

    def __init__(
        self,
        *,
        reference_bbox: tuple[float, float, float, float] | None = (
            ALGERIA_REFERENCE_BBOX
        ),
    ) -> None:
        self.reference_bbox = reference_bbox

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def validate_paths(
        self,
        normalized_path: Path | str,
        *,
        rejected_path: Path | str | None = None,
        metadata_path: Path | str | None = None,
        raw_path: Path | str | None = None,
    ) -> OrganizerValidationResult:
        """Validate the organizer files on disk without modifying them."""

        normalized = Path(normalized_path).expanduser().resolve()
        rejected = (
            Path(rejected_path).expanduser().resolve()
            if rejected_path is not None
            else None
        )
        metadata = (
            Path(metadata_path).expanduser().resolve()
            if metadata_path is not None
            else None
        )
        raw = Path(raw_path).expanduser().resolve() if raw_path is not None else None

        LOGGER.info("Reading organizer normalized data: %s", normalized)
        normalized_frame = self._read_csv(normalized)
        rejected_frame = self._read_csv(rejected) if rejected is not None else None
        raw_frame = self._read_raw(raw) if raw is not None else None

        validated: dict[str, ValidatedFrame] = {
            "normalized": self.validate_frame(
                normalized_frame,
                expected_is_valid=True,
                name="normalized",
                path=normalized,
                raw_frame=raw_frame,
                raw_path=raw,
            )
        }
        if rejected_frame is not None:
            validated["rejected"] = self.validate_frame(
                rejected_frame,
                expected_is_valid=False,
                name="rejected",
                path=rejected,
                raw_frame=raw_frame,
                raw_path=raw,
            )

        issues = self._build_issues_frame(validated)
        duplicate_groups = self._build_duplicate_groups(validated["normalized"])
        summary = self._build_summary(
            paths={
                "normalized": normalized,
                "rejected": rejected,
                "metadata": metadata,
                "raw": raw,
            },
            validated=validated,
            raw_frame=raw_frame,
            metadata_path=metadata,
        )
        return OrganizerValidationResult(
            summary=summary,
            validated=validated,
            issues=issues,
            duplicate_groups=duplicate_groups,
        )

    def validate_frame(
        self,
        frame: pd.DataFrame,
        *,
        expected_is_valid: bool = True,
        name: str = "normalized",
        path: Path | str | None = None,
        raw_frame: pd.DataFrame | None = None,
        raw_path: Path | str | None = None,
    ) -> ValidatedFrame:
        """Validate one organizer-shaped DataFrame.

        Empty input and missing columns raise the existing FIRMS exceptions so
        callers get the same failure semantics as the NASA loader.
        """

        if not isinstance(frame, pd.DataFrame):
            raise TypeError("frame must be a pandas DataFrame")

        source_path = Path(path) if path is not None else Path("<dataframe>")
        if frame.empty:
            raise EmptyRawFileError(source_path)

        missing = [column for column in ORGANIZER_COLUMNS if column not in frame.columns]
        if missing:
            raise MissingColumnsError(missing, source_path)

        raw_path_resolved = (
            Path(raw_path).expanduser().resolve() if raw_path is not None else None
        )
        source = frame.copy().reset_index(drop=True)
        source_columns = tuple(str(column) for column in source.columns)
        row_count = len(source)

        hard_issues: list[set[str]] = [set() for _ in range(row_count)]
        investigation_issues: list[set[str]] = [set() for _ in range(row_count)]

        def mark(mask: pd.Series | np.ndarray, code: str, severity: str) -> None:
            values = (
                mask.to_numpy(dtype=bool)
                if isinstance(mask, pd.Series)
                else np.asarray(mask, dtype=bool)
            )
            if values.shape[0] != row_count:
                raise ValueError("issue mask length does not match frame")
            target = hard_issues if severity == SEVERITY_HARD else investigation_issues
            for position in np.flatnonzero(values):
                target[int(position)].add(code)

        # -- Detection identifier -------------------------------------
        detection_id = _text(source, "detection_id")
        mark(detection_id.eq(""), "missing_detection_id", SEVERITY_HARD)

        # -- Acquisition timestamp ------------------------------------
        timestamp_text = _text(source, "acq_datetime_utc")
        timestamp_format_ok = timestamp_text.str.fullmatch(_TIMESTAMP_PATTERN)
        timestamp_parsed = pd.to_datetime(
            timestamp_text.where(timestamp_format_ok),
            format="%Y-%m-%dT%H:%M:%SZ",
            errors="coerce",
            utc=True,
        )
        mark(
            timestamp_text.eq(""),
            "missing_acq_datetime_utc",
            SEVERITY_HARD,
        )
        mark(
            timestamp_text.ne("") & ~timestamp_format_ok,
            "invalid_acq_datetime_utc",
            SEVERITY_HARD,
        )
        mark(
            timestamp_format_ok & timestamp_parsed.isna(),
            "invalid_acq_datetime_utc",
            SEVERITY_HARD,
        )

        # -- Coordinates ----------------------------------------------
        latitude_text = _text(source, "latitude")
        longitude_text = _text(source, "longitude")
        latitude_num = pd.to_numeric(latitude_text, errors="coerce")
        longitude_num = pd.to_numeric(longitude_text, errors="coerce")
        latitude_finite = _finite(latitude_num)
        longitude_finite = _finite(longitude_num)
        latitude_in_range = latitude_finite & latitude_num.between(-90.0, 90.0)
        longitude_in_range = longitude_finite & longitude_num.between(-180.0, 180.0)

        mark(latitude_text.eq(""), "missing_latitude", SEVERITY_HARD)
        mark(
            latitude_text.ne("") & ~latitude_finite,
            "invalid_latitude",
            SEVERITY_HARD,
        )
        mark(
            latitude_finite & ~latitude_in_range,
            "latitude_out_of_range",
            SEVERITY_HARD,
        )
        mark(longitude_text.eq(""), "missing_longitude", SEVERITY_HARD)
        mark(
            longitude_text.ne("") & ~longitude_finite,
            "invalid_longitude",
            SEVERITY_HARD,
        )
        mark(
            longitude_finite & ~longitude_in_range,
            "longitude_out_of_range",
            SEVERITY_HARD,
        )

        # -- Fire radiative power -------------------------------------
        frp_text = _text(source, "frp_mw")
        frp_num = pd.to_numeric(frp_text, errors="coerce")
        frp_finite = _finite(frp_num)
        mark(frp_text.eq(""), "frp_missing", SEVERITY_INVESTIGATION)
        mark(
            frp_text.ne("") & ~frp_finite,
            "invalid_frp",
            SEVERITY_HARD,
        )
        mark(
            frp_finite & frp_num.lt(0.0),
            "negative_frp",
            SEVERITY_INVESTIGATION,
        )

        # -- Confidence ------------------------------------------------
        confidence_raw = _text(source, "confidence_raw")
        confidence_class = _text(source, "confidence_class").str.lower()
        confidence_score_text = _text(source, "confidence_score")
        confidence_score = pd.to_numeric(confidence_score_text, errors="coerce")
        confidence_score_finite = _finite(confidence_score)
        confidence_score_missing = confidence_score_text.eq("")

        mark(
            confidence_raw.eq("") | confidence_score_missing,
            "confidence_missing",
            SEVERITY_INVESTIGATION,
        )
        mark(
            ~confidence_class.isin(VALID_CONFIDENCE_CLASSES),
            "invalid_confidence_class",
            SEVERITY_HARD,
        )
        mark(
            ~confidence_score_missing & ~confidence_score_finite,
            "invalid_confidence_score",
            SEVERITY_HARD,
        )
        mark(
            confidence_score_finite
            & (
                ~confidence_score.between(0.0, 100.0)
                | (confidence_score % 1 != 0)
            ),
            "invalid_confidence_score",
            SEVERITY_HARD,
        )
        mark(
            confidence_raw.eq("") & confidence_class.ne("unknown"),
            "confidence_inconsistent",
            SEVERITY_HARD,
        )
        mark(
            confidence_raw.ne("") & confidence_class.eq("unknown"),
            "confidence_inconsistent",
            SEVERITY_HARD,
        )
        mark(
            confidence_score_missing & confidence_class.ne("unknown"),
            "confidence_inconsistent",
            SEVERITY_HARD,
        )
        mark(
            ~confidence_score_missing & confidence_class.eq("unknown"),
            "confidence_inconsistent",
            SEVERITY_HARD,
        )

        # -- Satellite and day/night ----------------------------------
        satellite = _text(source, "satellite")
        daynight = _text(source, "daynight").str.upper()
        mark(satellite.eq(""), "satellite_missing", SEVERITY_INVESTIGATION)
        mark(
            satellite.str.upper().eq("UNKNOWN"),
            "satellite_unknown",
            SEVERITY_INVESTIGATION,
        )
        mark(daynight.eq(""), "daynight_missing", SEVERITY_INVESTIGATION)
        mark(
            daynight.ne("") & ~daynight.isin(VALID_DAYNIGHT),
            "invalid_daynight",
            SEVERITY_HARD,
        )

        # -- Source traceability --------------------------------------
        source_file = _text(source, "source_file")
        source_row_text = _text(source, "source_row_number")
        source_row = pd.to_numeric(source_row_text, errors="coerce")
        source_row_finite = _finite(source_row)
        source_row_integer = source_row_finite & (source_row % 1 == 0)
        source_row_valid = source_row_integer & source_row.ge(2.0)

        mark(source_file.eq(""), "missing_source_file", SEVERITY_HARD)
        mark(~source_row_valid, "invalid_source_row_number", SEVERITY_HARD)
        mark(
            source_row_text.ne("") & source_row_text.duplicated(keep=False),
            "duplicate_source_row_number",
            SEVERITY_HARD,
        )
        if raw_path_resolved is not None:
            mark(
                source_file.ne("") & source_file.ne(raw_path_resolved.name),
                "source_file_mismatch",
                SEVERITY_HARD,
            )

        if raw_frame is not None:
            if "detection_id" not in raw_frame.columns:
                raise MissingColumnsError(["detection_id"], raw_path_resolved or Path("<raw>"))
            raw_ids = raw_frame["detection_id"].astype(str).str.strip().to_numpy()
            raw_count = len(raw_ids)
            raw_row_index = source_row - 2.0
            row_index_in_raw = raw_row_index.where(
                source_row_valid & raw_row_index.between(0.0, raw_count - 1)
            )
            out_of_range = source_row_valid & raw_row_index.gt(raw_count - 1)
            mark(out_of_range, "source_row_out_of_range", SEVERITY_HARD)

            mismatch = pd.Series(False, index=source.index, dtype=bool)
            comparable = row_index_in_raw.notna()
            if bool(comparable.any()):
                positions = row_index_in_raw.loc[comparable].astype(int).to_numpy()
                mismatch.loc[comparable] = (
                    detection_id.loc[comparable].to_numpy() != raw_ids[positions]
                )
            mark(mismatch, "source_row_id_mismatch", SEVERITY_HARD)

        # -- Validity flag and organizer quality flags ----------------
        is_valid_text = _text(source, "is_valid").str.lower()
        is_valid_known = is_valid_text.isin(VALID_BOOLEAN_TEXT)
        is_valid_true = is_valid_text.isin(("true", "1"))
        mark(~is_valid_known, "invalid_is_valid", SEVERITY_HARD)
        if expected_is_valid:
            mark(
                is_valid_known & ~is_valid_true,
                "is_valid_false_in_clean",
                SEVERITY_HARD,
            )
        else:
            mark(
                is_valid_known & is_valid_true,
                "is_valid_true_in_rejected",
                SEVERITY_HARD,
            )

        parsed_quality_flags: list[tuple[str, ...]] = []
        quality_flags_ok: list[bool] = []
        for value in source["quality_flags"].astype(str):
            text = value.strip()
            if not text:
                parsed: object = []
                ok = True
            else:
                try:
                    parsed = json.loads(text)
                    ok = isinstance(parsed, list) and all(
                        isinstance(item, str) for item in parsed
                    )
                except (TypeError, ValueError):
                    parsed = []
                    ok = False
            quality_flags_ok.append(ok)
            parsed_quality_flags.append(tuple(parsed) if ok else ())

        mark(
            ~pd.Series(quality_flags_ok, index=source.index, dtype=bool),
            "invalid_quality_flags",
            SEVERITY_HARD,
        )
        for position, flags in enumerate(parsed_quality_flags):
            for flag in flags:
                severity = QUALITY_FLAG_SEVERITY.get(flag)
                if severity is None:
                    investigation_issues[position].add(
                        f"organizer_quality_flag:{flag}"
                    )
                elif severity == SEVERITY_HARD:
                    hard_issues[position].add(flag)
                else:
                    investigation_issues[position].add(flag)

        # -- Duplicate detection --------------------------------------
        duplicate_detection_id = detection_id.ne("") & detection_id.duplicated(
            keep=False
        )
        mark(
            duplicate_detection_id,
            "duplicate_detection_id",
            SEVERITY_INVESTIGATION,
        )
        duplicate_payload = source.duplicated(
            subset=list(_PAYLOAD_COLUMNS), keep=False
        )
        mark(duplicate_payload, "duplicate_payload", SEVERITY_INVESTIGATION)

        detection_group_size = (
            detection_id.map(detection_id.value_counts()).fillna(0).astype(int)
        )
        payload_group_size = (
            source.groupby(list(_PAYLOAD_COLUMNS), dropna=False)["detection_id"]
            .transform("size")
            .astype(int)
        )
        canonical_source_row = pd.to_numeric(
            source.groupby(detection_id)["source_row_number"].transform("min"),
            errors="coerce",
        )
        is_canonical_record = (
            ~duplicate_detection_id | source_row.eq(canonical_source_row)
        )

        # -- Approximate Algeria coverage -----------------------------
        if self.reference_bbox is not None:
            min_lon, min_lat, max_lon, max_lat = self.reference_bbox
            inside_bbox = latitude_num.between(min_lat, max_lat) & (
                longitude_num.between(min_lon, max_lon)
            )
            mark(
                latitude_in_range
                & longitude_in_range
                & ~inside_bbox,
                "outside_algeria_reference_bbox",
                SEVERITY_INVESTIGATION,
            )

        # -- Final status ---------------------------------------------
        statuses: list[str] = []
        for position in range(row_count):
            if not expected_is_valid:
                statuses.append(STATUS_REJECTED)
            elif hard_issues[position]:
                statuses.append(STATUS_INVALID)
            elif investigation_issues[position]:
                statuses.append(STATUS_INVESTIGATION)
            else:
                statuses.append(STATUS_VALID)

        annotated = source.copy()
        annotated["validation_status"] = statuses
        annotated["validation_hard_issues"] = [
            ";".join(sorted(issues)) for issues in hard_issues
        ]
        annotated["validation_investigation_issues"] = [
            ";".join(sorted(issues)) for issues in investigation_issues
        ]
        annotated["duplicate_detection_group_size"] = (
            detection_group_size.to_numpy(dtype=int)
        )
        annotated["duplicate_payload_group_size"] = (
            payload_group_size.to_numpy(dtype=int)
        )
        annotated["is_canonical_duplicate_record"] = (
            is_canonical_record.fillna(False).to_numpy(dtype=bool)
        )

        hard_tuples = [tuple(sorted(issues)) for issues in hard_issues]
        investigation_tuples = [
            tuple(sorted(issues)) for issues in investigation_issues
        ]

        status_counts = Counter(statuses)
        LOGGER.info(
            "%s validation: %d rows -> valid=%d, investigation=%d, "
            "invalid=%d, rejected=%d",
            name,
            row_count,
            status_counts.get(STATUS_VALID, 0),
            status_counts.get(STATUS_INVESTIGATION, 0),
            status_counts.get(STATUS_INVALID, 0),
            status_counts.get(STATUS_REJECTED, 0),
        )
        return ValidatedFrame(
            name=name,
            path=source_path,
            source_columns=source_columns,
            frame=annotated,
            hard_issues=hard_tuples,
            investigation_issues=investigation_tuples,
            parsed_quality_flags=parsed_quality_flags,
        )

    # ------------------------------------------------------------------
    # Input helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _read_csv(path: Path) -> pd.DataFrame:
        if not path.is_file():
            raise FileNotFoundError(path)
        try:
            frame = pd.read_csv(
                path,
                dtype=str,
                keep_default_na=False,
                na_filter=False,
                encoding="utf-8-sig",
            )
        except pd.errors.EmptyDataError as exc:
            raise EmptyRawFileError(path) from exc
        if frame.empty:
            raise EmptyRawFileError(path)
        return frame

    @staticmethod
    def _read_raw(path: Path) -> pd.DataFrame:
        frame = OrganizerFirmsValidator._read_csv(path)
        if "detection_id" not in frame.columns:
            raise MissingColumnsError(["detection_id"], path)
        return frame

    # ------------------------------------------------------------------
    # Report helpers
    # ------------------------------------------------------------------
    def _build_summary(
        self,
        *,
        paths: dict[str, Path | None],
        validated: dict[str, ValidatedFrame],
        raw_frame: pd.DataFrame | None,
        metadata_path: Path | None,
    ) -> dict[str, object]:
        datasets = {
            name: self._dataset_summary(item) for name, item in validated.items()
        }

        status_totals: Counter[str] = Counter()
        hard_issue_totals: Counter[str] = Counter()
        investigation_issue_totals: Counter[str] = Counter()
        quality_flag_totals: Counter[str] = Counter()
        for item in validated.values():
            status_totals.update(item.frame["validation_status"].value_counts().to_dict())
            for issues in item.hard_issues:
                hard_issue_totals.update(issues)
            for issues in item.investigation_issues:
                investigation_issue_totals.update(issues)
            for flags in item.parsed_quality_flags:
                quality_flag_totals.update(flags)

        metadata = self._read_metadata(metadata_path)
        traceability = self._traceability(raw_frame, validated)
        metadata_check = self._check_metadata(
            metadata=metadata,
            metadata_path=metadata_path,
            raw_path=paths.get("raw"),
            raw_frame=raw_frame,
            validated=validated,
            quality_flag_totals=quality_flag_totals,
        )

        warnings: list[str] = []
        if status_totals.get(STATUS_INVALID, 0):
            warnings.append(
                f"{status_totals[STATUS_INVALID]} normalized rows failed hard "
                "contract checks and must not be clustered as-is."
            )
        duplicate_groups = int(
            datasets.get("normalized", {}).get("duplicates", {}).get(
                "detection_id_groups", 0
            )
        )
        if duplicate_groups:
            warnings.append(
                f"{duplicate_groups} duplicate detection_id groups exist; one "
                "canonical row per group must be selected before clustering."
            )
        if metadata_check["available"] and not metadata_check["consistent"]:
            warnings.append(
                "The organizer metadata does not fully match the validated files; "
                "see metadata_check for field-level differences."
            )
        if traceability.get("source_row_mismatches", 0):
            warnings.append(
                f"{traceability['source_row_mismatches']} source-row traceability "
                "mismatches were found against the raw CSV."
            )

        generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        return {
            "summary_version": "1.0",
            "module": "P01_FIREFINGERPRINT",
            "phase": "thermal_observation_validation",
            "dataset": "organizer_firms_thermal_detections",
            "generated_at_utc": generated_at,
            "is_operational": False,
            "requires_human_review": True,
            "input_paths": {
                key: (str(value) if value is not None else None)
                for key, value in paths.items()
            },
            "source_sha256": {
                key: (self._sha256(value) if value is not None and value.is_file() else None)
                for key, value in paths.items()
            },
            "schema": {
                "columns": list(ORGANIZER_COLUMNS),
                "column_types": dict(ORGANIZER_COLUMN_TYPES),
                "duplicate_payload_columns": list(_PAYLOAD_COLUMNS),
            },
            "rules": {
                "valid": (
                    "All hard contract checks pass and no investigation finding "
                    "is present."
                ),
                "investigation_required": (
                    "Hard contract checks pass but at least one retained quality "
                    "issue, duplicate or coverage concern needs review."
                ),
                "invalid": "At least one hard contract check fails.",
                "rejected": (
                    "Row is in the organizer rejected file; the original "
                    "quarantine decision is preserved."
                ),
                "confidence_note": (
                    "confidence_score is ordinal only and is never a calibrated "
                    "probability."
                ),
                "reference_bbox": list(self.reference_bbox)
                if self.reference_bbox is not None
                else None,
                "reference_bbox_note": ALGERIA_REFERENCE_BBOX_NOTE
                if self.reference_bbox is not None
                else None,
            },
            "totals": {
                "raw_rows": len(raw_frame) if raw_frame is not None else None,
                "normalized_rows": len(validated["normalized"].frame),
                "rejected_rows": (
                    len(validated["rejected"].frame)
                    if "rejected" in validated
                    else 0
                ),
                "status_counts": {
                    status: int(status_totals.get(status, 0))
                    for status in STATUS_ORDER
                },
                "hard_issue_counts": dict(sorted(hard_issue_totals.items())),
                "investigation_issue_counts": dict(
                    sorted(investigation_issue_totals.items())
                ),
                "normalized_hard_issue_counts": dict(
                    datasets["normalized"]["hard_issue_counts"]
                ),
                "normalized_investigation_issue_counts": dict(
                    datasets["normalized"]["investigation_issue_counts"]
                ),
                "rejected_hard_issue_counts": dict(
                    datasets.get("rejected", {}).get("hard_issue_counts", {})
                ),
                "rejected_investigation_issue_counts": dict(
                    datasets.get("rejected", {}).get(
                        "investigation_issue_counts", {}
                    )
                ),
                "organizer_quality_flag_counts": dict(
                    sorted(quality_flag_totals.items())
                ),
                "contract_is_valid_counts": self._is_valid_counts(validated),
            },
            "datasets": datasets,
            "traceability": traceability,
            "metadata_check": metadata_check,
            "warnings": warnings,
            "notes": [
                "The raw organizer CSV and the existing normalized CSV were read "
                "only; neither was modified.",
                "No rows were dropped. Rejected rows remain in the rejected "
                "dataset and every non-valid row has a recorded finding.",
                "The organizer dataset is simulated/demo data, not a live "
                "operational feed.",
                "Duplicate detection_id rows are preserved and marked; a "
                "canonical-row policy is a P01 clustering decision.",
            ],
        }

    @staticmethod
    def _is_valid_counts(
        validated: dict[str, ValidatedFrame],
    ) -> dict[str, int]:
        counts: Counter[str] = Counter()
        for item in validated.values():
            values = (
                item.frame["is_valid"]
                .astype(str)
                .str.strip()
                .str.lower()
                .map({"true": "true", "1": "true", "false": "false", "0": "false"})
                .fillna("invalid")
            )
            counts.update(values)
        return {
            key: int(counts.get(key, 0))
            for key in ("true", "false", "invalid")
        }

    @staticmethod
    def _dataset_summary(item: ValidatedFrame) -> dict[str, object]:
        frame = item.frame
        total = len(frame)
        status_counts = Counter(frame["validation_status"].tolist())
        hard_counts: Counter[str] = Counter()
        investigation_counts: Counter[str] = Counter()
        for issues in item.hard_issues:
            hard_counts.update(issues)
        for issues in item.investigation_issues:
            investigation_counts.update(issues)

        missingness = {
            column: int(_text(frame, column).eq("").sum())
            for column in ORGANIZER_COLUMNS
        }

        latitude = pd.to_numeric(_text(frame, "latitude"), errors="coerce")
        longitude = pd.to_numeric(_text(frame, "longitude"), errors="coerce")
        frp = pd.to_numeric(_text(frame, "frp_mw"), errors="coerce")
        confidence_score = pd.to_numeric(
            _text(frame, "confidence_score"), errors="coerce"
        )
        timestamps = pd.to_datetime(
            _text(frame, "acq_datetime_utc").where(
                _text(frame, "acq_datetime_utc").str.fullmatch(_TIMESTAMP_PATTERN)
            ),
            format="%Y-%m-%dT%H:%M:%SZ",
            errors="coerce",
            utc=True,
        )

        detection_group_sizes = frame.groupby("detection_id").size()
        duplicate_id_groups = int((detection_group_sizes > 1).sum())
        duplicate_id_rows = int(
            (frame["duplicate_detection_group_size"] > 1).sum()
        )
        payload_group_sizes = frame.groupby(
            list(_PAYLOAD_COLUMNS), dropna=False
        ).size()
        duplicate_payload_groups = int((payload_group_sizes > 1).sum())
        duplicate_payload_rows = int(
            (frame["duplicate_payload_group_size"] > 1).sum()
        )
        noncanonical_rows = int(
            (~frame["is_canonical_duplicate_record"].astype(bool)).sum()
        )

        quality_flags: Counter[str] = Counter()
        for flags in item.parsed_quality_flags:
            quality_flags.update(flags)

        return {
            "name": item.name,
            "path": str(item.path),
            "rows": total,
            "status_counts": {
                status: int(status_counts.get(status, 0)) for status in STATUS_ORDER
            },
            "hard_issue_counts": dict(sorted(hard_counts.items())),
            "investigation_issue_counts": dict(sorted(investigation_counts.items())),
            "organizer_quality_flag_counts": dict(sorted(quality_flags.items())),
            "schema": {
                "source_columns": list(item.source_columns),
                "extra_source_columns": [
                    column
                    for column in item.source_columns
                    if column not in ORGANIZER_COLUMNS
                ],
            },
            "missingness": missingness,
            "time_range_utc": {
                "min": _iso_z(timestamps.min()),
                "max": _iso_z(timestamps.max()),
                "parse_failures": int(timestamps.isna().sum()),
            },
            "bounding_box": {
                "min_latitude": _optional_float(latitude.min()),
                "min_longitude": _optional_float(longitude.min()),
                "max_latitude": _optional_float(latitude.max()),
                "max_longitude": _optional_float(longitude.max()),
            },
            "frp_mw": {
                "available": int(frp.notna().sum()),
                "missing": int(frp.isna().sum()),
                "negative": int(frp.lt(0.0).sum()),
                "sentinel_negative_999": int(frp.eq(-999.0).sum()),
                "zero": int(frp.eq(0.0).sum()),
                "min": _optional_float(frp.min()),
                "max": _optional_float(frp.max()),
                "median": _optional_float(frp.median()),
                "mean": _optional_float(frp.mean()),
                "positive_count": int(frp.gt(0.0).sum()),
                "positive_min": _optional_float(frp[frp.gt(0.0)].min()),
                "positive_max": _optional_float(frp[frp.gt(0.0)].max()),
                "positive_median": _optional_float(frp[frp.gt(0.0)].median()),
                "positive_mean": _optional_float(frp[frp.gt(0.0)].mean()),
            },
            "confidence": {
                "class_counts": {
                    key: int(value)
                    for key, value in frame["confidence_class"]
                    .astype(str)
                    .str.strip()
                    .str.lower()
                    .value_counts()
                    .items()
                },
                "raw_missing": int(_text(frame, "confidence_raw").eq("").sum()),
                "score_missing": int(
                    _text(frame, "confidence_score").eq("").sum()
                ),
                "score_min": _optional_float(confidence_score.min()),
                "score_max": _optional_float(confidence_score.max()),
                "score_note": "Ordinal only; not a calibrated probability.",
            },
            "satellite_counts": {
                key: int(value)
                for key, value in frame["satellite"]
                .astype(str)
                .str.strip()
                .value_counts()
                .items()
            },
            "daynight_counts": {
                key: int(value)
                for key, value in frame["daynight"]
                .astype(str)
                .str.strip()
                .value_counts()
                .items()
            },
            "source_file_counts": {
                key: int(value)
                for key, value in frame["source_file"]
                .astype(str)
                .str.strip()
                .value_counts()
                .items()
            },
            "source_row_number": {
                "min": _optional_int(
                    pd.to_numeric(_text(frame, "source_row_number"), errors="coerce").min()
                ),
                "max": _optional_int(
                    pd.to_numeric(_text(frame, "source_row_number"), errors="coerce").max()
                ),
                "unique": int(
                    _text(frame, "source_row_number").nunique(dropna=False)
                ),
            },
            "duplicates": {
                "detection_id_groups": duplicate_id_groups,
                "detection_id_rows": duplicate_id_rows,
                "payload_groups": duplicate_payload_groups,
                "payload_rows": duplicate_payload_rows,
                "noncanonical_rows": noncanonical_rows,
            },
        }

    @staticmethod
    def _traceability(
        raw_frame: pd.DataFrame | None,
        validated: dict[str, ValidatedFrame],
    ) -> dict[str, object]:
        if raw_frame is None:
            return {
                "raw_available": False,
                "raw_rows": None,
                "mapped_source_rows": None,
                "unmapped_source_rows": None,
                "source_row_mismatches": 0,
                "ids_missing_from_raw": 0,
                "raw_ids_not_in_outputs": 0,
                "source_row_numbers_unique": None,
            }

        raw_ids = raw_frame["detection_id"].astype(str).str.strip()
        raw_id_set = set(raw_ids)
        output_ids: set[str] = set()
        mapped_source_rows: set[int] = set()
        mismatch_count = 0
        source_row_values: list[str] = []

        for item in validated.values():
            frame = item.frame
            output_ids.update(frame["detection_id"].astype(str).str.strip())
            source_rows = pd.to_numeric(
                _text(frame, "source_row_number"), errors="coerce"
            )
            source_row_values.extend(_text(frame, "source_row_number").tolist())
            for value in source_rows.dropna():
                integer = int(value)
                if 2 <= integer <= len(raw_frame) + 1:
                    mapped_source_rows.add(integer)
            mismatch_count += sum(
                1
                for issues in item.hard_issues
                if {"source_row_id_mismatch", "source_row_out_of_range"} & set(issues)
            )

        expected_source_rows = set(range(2, len(raw_frame) + 2))
        return {
            "raw_available": True,
            "raw_rows": len(raw_frame),
            "mapped_source_rows": len(mapped_source_rows),
            "unmapped_source_rows": len(expected_source_rows - mapped_source_rows),
            "source_row_mismatches": mismatch_count,
            "ids_missing_from_raw": len(output_ids - raw_id_set),
            "raw_ids_not_in_outputs": len(raw_id_set - output_ids),
            "source_row_numbers_unique": len(source_row_values)
            == len(set(source_row_values)),
        }

    @staticmethod
    def _read_metadata(metadata_path: Path | None) -> dict[str, object] | None:
        if metadata_path is None or not metadata_path.is_file():
            return None
        try:
            payload = json.loads(metadata_path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError, TypeError):
            return None
        return payload if isinstance(payload, dict) else None

    @staticmethod
    def _check_metadata(
        *,
        metadata: dict[str, object] | None,
        metadata_path: Path | None,
        raw_path: Path | None,
        raw_frame: pd.DataFrame | None,
        validated: dict[str, ValidatedFrame],
        quality_flag_totals: Counter[str],
    ) -> dict[str, object]:
        if metadata is None:
            return {
                "available": False,
                "path": str(metadata_path) if metadata_path is not None else None,
                "consistent": False,
                "checks": {},
            }

        checks: dict[str, dict[str, object]] = {}

        row_expectations = {
            "rows_raw": len(raw_frame) if raw_frame is not None else None,
            "rows_clean": len(validated["normalized"].frame),
            "rows_rejected": (
                len(validated["rejected"].frame)
                if "rejected" in validated
                else 0
            ),
        }
        for key, actual in row_expectations.items():
            if key in metadata and actual is not None:
                declared = metadata[key]
                checks[key] = {
                    "metadata": declared,
                    "actual": actual,
                    "ok": declared == actual,
                }

        if raw_path is not None and raw_path.is_file():
            declared_sha = metadata.get("source_sha256")
            if declared_sha:
                actual_sha = sha256_file(raw_path)
                checks["source_sha256"] = {
                    "metadata": declared_sha,
                    "actual": actual_sha,
                    "ok": declared_sha == actual_sha,
                }

        declared_flags = metadata.get("flag_counts")
        if isinstance(declared_flags, dict):
            for flag, value in sorted(declared_flags.items()):
                actual = int(quality_flag_totals.get(str(flag), 0))
                checks[f"flag_counts.{flag}"] = {
                    "metadata": value,
                    "actual": actual,
                    "ok": value == actual,
                }

        consistent = bool(checks) and all(
            bool(check.get("ok")) for check in checks.values()
        )
        return {
            "available": True,
            "path": str(metadata_path) if metadata_path is not None else None,
            "consistent": consistent,
            "checks": checks,
        }

    @staticmethod
    def _build_issues_frame(
        validated: dict[str, ValidatedFrame],
    ) -> pd.DataFrame:
        rows: list[dict[str, object]] = []
        for name, item in validated.items():
            frame = item.frame
            for position in range(len(frame)):
                detection_id = frame.at[position, "detection_id"]
                source_row_number = frame.at[position, "source_row_number"]
                status = frame.at[position, "validation_status"]
                for severity, issues in (
                    (SEVERITY_HARD, item.hard_issues[position]),
                    (SEVERITY_INVESTIGATION, item.investigation_issues[position]),
                ):
                    for code in issues:
                        rows.append(
                            {
                                "dataset": name,
                                "detection_id": detection_id,
                                "source_row_number": source_row_number,
                                "validation_status": status,
                                "severity": severity,
                                "issue_code": code,
                            }
                        )
        return pd.DataFrame(
            rows,
            columns=[
                "dataset",
                "detection_id",
                "source_row_number",
                "validation_status",
                "severity",
                "issue_code",
            ],
        )

    @staticmethod
    def _build_duplicate_groups(
        validated: ValidatedFrame,
    ) -> pd.DataFrame:
        frame = validated.frame
        duplicates = frame[frame["duplicate_detection_group_size"] > 1].copy()
        if duplicates.empty:
            return pd.DataFrame(
                columns=[
                    "detection_id",
                    "duplicate_group_size",
                    "source_row_numbers",
                    "canonical_source_row_number",
                    "acq_datetime_utc",
                    "latitude",
                    "longitude",
                    "frp_mw",
                    "confidence_raw",
                    "confidence_class",
                    "confidence_score",
                    "satellite",
                    "daynight",
                    "payload_sha256",
                ]
            )

        rows: list[dict[str, object]] = []
        for detection_id, group in duplicates.groupby("detection_id", sort=True):
            group = group.sort_values("source_row_number")
            canonical = group[group["is_canonical_duplicate_record"].astype(bool)]
            canonical_row = (
                canonical.iloc[0] if not canonical.empty else group.iloc[0]
            )
            payload = "\u001f".join(
                str(canonical_row[column]) for column in _PAYLOAD_COLUMNS
            )
            rows.append(
                {
                    "detection_id": detection_id,
                    "duplicate_group_size": len(group),
                    "source_row_numbers": "|".join(
                        group["source_row_number"].astype(str)
                    ),
                    "canonical_source_row_number": canonical_row[
                        "source_row_number"
                    ],
                    "acq_datetime_utc": canonical_row["acq_datetime_utc"],
                    "latitude": canonical_row["latitude"],
                    "longitude": canonical_row["longitude"],
                    "frp_mw": canonical_row["frp_mw"],
                    "confidence_raw": canonical_row["confidence_raw"],
                    "confidence_class": canonical_row["confidence_class"],
                    "confidence_score": canonical_row["confidence_score"],
                    "satellite": canonical_row["satellite"],
                    "daynight": canonical_row["daynight"],
                    "payload_sha256": hashlib.sha256(
                        payload.encode("utf-8")
                    ).hexdigest(),
                }
            )
        return pd.DataFrame(rows)

    @staticmethod
    def _sha256(path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()


def write_validation_outputs(
    result: OrganizerValidationResult,
    output_dir: Path | str,
) -> dict[str, str]:
    """Write the validation summary, issue ledger and duplicate groups.

    The organizer normalized/rejected files are never touched.
    """

    output = Path(output_dir).expanduser().resolve()
    output.mkdir(parents=True, exist_ok=True)

    summary_path = output / "firms_thermal_detections_validation_summary.json"
    issues_path = output / "firms_thermal_detections_validation_issues.csv"
    duplicates_path = output / "firms_thermal_detections_duplicate_groups.csv"

    _write_json_atomic(result.summary, summary_path)
    _write_csv_atomic(result.issues, issues_path)
    _write_csv_atomic(result.duplicate_groups, duplicates_path)

    LOGGER.info("Wrote validation summary: %s", summary_path)
    LOGGER.info("Wrote validation issue ledger: %s", issues_path)
    LOGGER.info("Wrote duplicate groups: %s", duplicates_path)
    return {
        "summary": str(summary_path),
        "issues": str(issues_path),
        "duplicate_groups": str(duplicates_path),
    }


def _write_json_atomic(payload: dict[str, object], target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        dir=target.parent,
        delete=False,
        suffix=".tmp",
    )
    temporary = Path(handle.name)
    try:
        with handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        os.replace(temporary, target)
    finally:
        if temporary.exists():
            temporary.unlink()


def _write_csv_atomic(frame: pd.DataFrame, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        newline="",
        dir=target.parent,
        delete=False,
        suffix=".tmp",
    )
    temporary = Path(handle.name)
    try:
        with handle:
            frame.to_csv(handle, index=False, lineterminator="\n")
        os.replace(temporary, target)
    finally:
        if temporary.exists():
            temporary.unlink()


__all__ = [
    "ALGERIA_REFERENCE_BBOX",
    "ALGERIA_REFERENCE_BBOX_NOTE",
    "ORGANIZER_COLUMNS",
    "ORGANIZER_COLUMN_TYPES",
    "OrganizerFirmsValidator",
    "OrganizerValidationResult",
    "STATUS_INVALID",
    "STATUS_INVESTIGATION",
    "STATUS_REJECTED",
    "STATUS_VALID",
    "ValidatedFrame",
    "write_validation_outputs",
]
