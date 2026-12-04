
"""Validated weather matching for VIGIFEU DZ P02.

Conflicting organizer grid/time records are treated as ambiguous.
The original organizer dataset is never modified.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


REQUIRED_COLUMNS = {
    "grid_id",
    "latitude",
    "longitude",
    "timestamp_utc",
    "wind_speed_kmh",
    "wind_bearing_deg",
    "terrain_slope_deg",
    "fuel_dryness_index",
    "source_file",
    "is_valid",
}

NUMERIC_RANGES = {
    "latitude": (-90.0, 90.0),
    "longitude": (-180.0, 180.0),
    "wind_speed_kmh": (0.0, None),
    "wind_bearing_deg": (0.0, 360.0),
    "terrain_slope_deg": (0.0, 90.0),
    "fuel_dryness_index": (0.0, 1.0),
}

NON_FINITE_TEXT = {
    "nan", "+nan", "-nan",
    "inf", "+inf", "-inf",
    "infinity", "+infinity", "-infinity",
}

DUPLICATE_COMPARE_COLUMNS = [
    "latitude",
    "longitude",
    "wind_speed_kmh",
    "wind_bearing_deg",
    "terrain_slope_deg",
    "fuel_dryness_index",
]


@dataclass(frozen=True)
class WeatherMatchConfig:
    max_distance_km: float = 120.0
    max_time_delta_hours: float = 1.0
    time_policy: str = "either"


def _haversine_km(
    lat1: float,
    lon1: float,
    lat2: np.ndarray,
    lon2: np.ndarray,
) -> np.ndarray:

    radius_km = 6371.0088

    lat1_r = np.radians(lat1)
    lat2_r = np.radians(lat2)

    dlat = lat2_r - lat1_r
    dlon = np.radians(lon2 - lon1)

    a = (
        np.sin(dlat / 2.0) ** 2
        + np.cos(lat1_r)
        * np.cos(lat2_r)
        * np.sin(dlon / 2.0) ** 2
    )

    return 2.0 * radius_km * np.arcsin(
        np.sqrt(np.clip(a, 0.0, 1.0))
    )


def _source_row_number(row: pd.Series) -> int:

    original = row.get("source_row_number")

    if pd.notna(original):
        return int(original)

    return int(row["_source_row_number"])


def validate_wind_grid(
    csv_path: str | Path,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Validate weather records and identify ambiguous duplicates.

    Conflicting records sharing grid_id and timestamp_utc
    are all rejected from operational matching.

    Exact repeated records retain only their first occurrence.

    Every rejection includes its source row and reason.
    """

    path = Path(csv_path)

    if not path.exists():
        raise FileNotFoundError(
            f"Wind/terrain dataset not found: {path}"
        )

    frame = pd.read_csv(
        path,
        keep_default_na=False,
    ).copy()

    missing_columns = REQUIRED_COLUMNS.difference(
        frame.columns
    )

    if missing_columns:
        raise ValueError(
            "Wind grid is missing required columns: "
            f"{sorted(missing_columns)}"
        )

    frame["_source_row_number"] = np.arange(
        2, len(frame) + 2
    )

    reasons: list[list[str]] = [
        [] for _ in range(len(frame))
    ]

    counters = {
        "missing_values": 0,
        "invalid_numeric_values": 0,
        "non_finite_values": 0,
        "out_of_range_values": 0,
        "invalid_timestamps": 0,
        "invalid_source_flags": 0,
    }

    def add_reason(
        mask: np.ndarray,
        reason: str,
    ) -> None:

        for index in np.flatnonzero(mask):
            reasons[int(index)].append(reason)

    # 1. GRID ID VALIDATION

    grid_text = (
        frame["grid_id"]
        .astype(str)
        .str.strip()
    )

    missing_grid = (
        frame["grid_id"].isna()
        | grid_text.eq("")
    ).to_numpy()

    counters["missing_values"] += int(
        missing_grid.sum()
    )

    add_reason(
        missing_grid,
        "missing_value:grid_id",
    )

    frame["grid_id"] = grid_text

    # 2. ORGANIZER VALIDITY FLAG

    validity_text = (
        frame["is_valid"]
        .astype(str)
        .str.strip()
        .str.lower()
    )

    source_valid = validity_text.isin(
        {"true", "1", "yes"}
    ).to_numpy()

    missing_flag = validity_text.eq("").to_numpy()

    counters["invalid_source_flags"] = int(
        (~source_valid).sum()
    )

    add_reason(
        missing_flag,
        "missing_is_valid_flag",
    )

    add_reason(
        (~source_valid) & (~missing_flag),
        "source_is_valid_false_or_unrecognized",
    )

    # 3. NUMERIC VALIDATION

    for column, (minimum, maximum) in NUMERIC_RANGES.items():

        raw = frame[column]

        text = (
            raw.astype(str)
            .str.strip()
            .str.lower()
        )

        missing = (
            raw.isna() | text.eq("")
        ).to_numpy()

        non_finite_text = text.isin(
            NON_FINITE_TEXT
        ).to_numpy()

        numeric = pd.to_numeric(
            raw,
            errors="coerce",
        )

        values = numeric.to_numpy(dtype=float)

        finite = np.isfinite(values)

        non_finite = (
            non_finite_text
            | (
                numeric.notna().to_numpy()
                & ~finite
            )
        )

        invalid_numeric = (
            numeric.isna().to_numpy()
            & ~missing
            & ~non_finite_text
        )

        counters["missing_values"] += int(
            missing.sum()
        )

        counters["non_finite_values"] += int(
            non_finite.sum()
        )

        counters["invalid_numeric_values"] += int(
            invalid_numeric.sum()
        )

        add_reason(
            missing,
            f"missing_value:{column}",
        )

        add_reason(
            invalid_numeric,
            f"invalid_numeric:{column}",
        )

        add_reason(
            non_finite,
            f"non_finite:{column}",
        )

        frame[column] = numeric

        in_range = finite.copy()

        if minimum is not None:
            in_range &= values >= minimum

        if maximum is not None:
            if column == "wind_bearing_deg":
                in_range &= values < maximum
            else:
                in_range &= values <= maximum

        out_of_range = finite & ~in_range

        counters["out_of_range_values"] += int(
            out_of_range.sum()
        )

        add_reason(
            out_of_range,
            f"out_of_range:{column}",
        )

    # 4. TIMESTAMP VALIDATION

    raw_timestamp = frame["timestamp_utc"]

    timestamp_text = (
        raw_timestamp.astype(str).str.strip()
    )

    missing_timestamp = (
        raw_timestamp.isna()
        | timestamp_text.eq("")
    ).to_numpy()

    parsed_timestamp = pd.to_datetime(
        raw_timestamp,
        utc=True,
        errors="coerce",
    )

    invalid_timestamp = (
        parsed_timestamp.isna().to_numpy()
        & ~missing_timestamp
    )

    counters["missing_values"] += int(
        missing_timestamp.sum()
    )

    counters["invalid_timestamps"] = int(
        invalid_timestamp.sum()
    )

    add_reason(
        missing_timestamp,
        "missing_value:timestamp_utc",
    )

    add_reason(
        invalid_timestamp,
        "invalid_timestamp:timestamp_utc",
    )

    frame["timestamp_utc"] = parsed_timestamp

    # 5. SOURCE FILE VALIDATION

    source_missing = (
        frame["source_file"].isna()
        | frame["source_file"]
        .astype(str)
        .str.strip()
        .eq("")
    ).to_numpy()

    add_reason(
        source_missing,
        "missing_value:source_file",
    )

    # 6. GRID/TIMESTAMP DUPLICATE AUDIT

    key_valid = (
        frame["grid_id"].notna()
        & frame["grid_id"].astype(str).str.strip().ne("")
        & frame["timestamp_utc"].notna()
    )

    duplicate_groups = frame.loc[
        key_valid
    ].groupby(
        ["grid_id", "timestamp_utc"],
        sort=False,
    )

    exact_duplicate_groups = 0
    exact_duplicate_rows = 0

    conflicting_groups: list[dict[str, Any]] = []

    for (grid_id, timestamp), group in duplicate_groups:

        if len(group) <= 1:
            continue

        varying_fields = [
            column
            for column in DUPLICATE_COMPARE_COLUMNS
            if group[column].nunique(
                dropna=False
            ) > 1
        ]

        indices = list(group.index)

        if not varying_fields:

            # Exact duplicates: retain the first occurrence.
            exact_duplicate_groups += 1
            exact_duplicate_rows += len(indices) - 1

            for index in indices[1:]:
                reasons[int(index)].append(
                    "exact_duplicate_grid_timestamp"
                )

        else:

            # Conflicting observations: reject ALL records
            # in the group, not just the later occurrence.
            for index in indices:
                reasons[int(index)].append(
                    "conflicting_duplicate_grid_timestamp"
                )

            first = group.iloc[0]

            conflicting_groups.append({
                "grid_id": str(grid_id),
                "timestamp_utc": (
                    timestamp.isoformat()
                    .replace("+00:00", "Z")
                ),
                "latitude": float(first["latitude"]),
                "longitude": float(first["longitude"]),
                "source_row_numbers": [
                    _source_row_number(group.loc[index])
                    for index in indices
                ],
                "conflicting_fields": varying_fields,
            })

    conflicting_rows = sum(
        len(item["source_row_numbers"])
        for item in conflicting_groups
    )

    # 7. PRESERVE REJECTION LEDGER

    rejected_indices = [
        index
        for index, row_reasons in enumerate(reasons)
        if row_reasons
    ]

    rejection_details = []

    for index in rejected_indices:

        row = frame.iloc[index]

        rejection_details.append({
            "source_row_number": _source_row_number(row),
            "grid_id": str(row["grid_id"]),
            "timestamp_utc": (
                row["timestamp_utc"].isoformat()
                if pd.notna(row["timestamp_utc"])
                else None
            ),
            "reasons": sorted(set(reasons[index])),
        })

    accepted_mask = np.array(
        [not row_reasons for row_reasons in reasons],
        dtype=bool,
    )

    accepted = frame.loc[
        accepted_mask
    ].copy().reset_index(drop=True)

    # 8. GRID BOUNDS FROM ALL VALID COORDINATES

    coordinates = frame[
        ["latitude", "longitude"]
    ].to_numpy(dtype=float)

    valid_coordinates = (
        np.isfinite(coordinates).all(axis=1)
        & (coordinates[:, 0] >= -90)
        & (coordinates[:, 0] <= 90)
        & (coordinates[:, 1] >= -180)
        & (coordinates[:, 1] <= 180)
    )

    valid_coords = coordinates[valid_coordinates]

    grid_bounds = None

    if len(valid_coords):

        grid_bounds = {
            "min_latitude": float(valid_coords[:, 0].min()),
            "max_latitude": float(valid_coords[:, 0].max()),
            "min_longitude": float(valid_coords[:, 1].min()),
            "max_longitude": float(valid_coords[:, 1].max()),
        }

    report = {
        "source_file": str(path),
        "total_rows": int(len(frame)),
        "accepted_rows": int(len(accepted)),
        "rejected_rows": int(len(rejection_details)),
        "validation_counts": counters,
        "grid_bounds": grid_bounds,
        "duplicate_audit": {
            "duplicate_groups": (
                exact_duplicate_groups
                + len(conflicting_groups)
            ),
            "exact_duplicate_groups": exact_duplicate_groups,
            "exact_duplicate_rows_rejected": exact_duplicate_rows,
            "conflicting_duplicate_groups": len(conflicting_groups),
            "conflicting_duplicate_rows_rejected": conflicting_rows,
            "conflicting_groups": conflicting_groups,
        },
        "rejection_details": rejection_details,
    }

    return accepted, report


def load_wind_grid(
    csv_path: str | Path,
) -> pd.DataFrame:

    accepted, report = validate_wind_grid(csv_path)

    if accepted.empty:
        raise ValueError(
            "No valid unambiguous weather records remain. "
            f"Validation report: {report}"
        )

    return accepted


def _validate_config(
    config: WeatherMatchConfig,
) -> None:

    try:
        distance = float(config.max_distance_km)
        time_delta = float(config.max_time_delta_hours)

    except (TypeError, ValueError) as exc:
        raise ValueError(
            "Weather tolerances must be numeric."
        ) from exc

    if not np.isfinite(distance) or distance <= 0:
        raise ValueError(
            "max_distance_km must be finite and positive."
        )

    if not np.isfinite(time_delta) or time_delta < 0:
        raise ValueError(
            "max_time_delta_hours must be finite and non-negative."
        )

    if config.time_policy not in {
        "either",
        "past_only",
        "future_only",
    }:
        raise ValueError(
            "time_policy must be either, past_only or future_only."
        )


def _time_direction_allowed(
    signed_delta: np.ndarray,
    policy: str,
) -> np.ndarray:

    if policy == "past_only":
        return signed_delta <= 0

    if policy == "future_only":
        return signed_delta >= 0

    return np.ones(len(signed_delta), dtype=bool)


def _candidate_score(
    distances: np.ndarray,
    time_deltas: np.ndarray,
    max_distance: float,
    max_time: float,
) -> np.ndarray:

    time_denominator = max(max_time, 1e-9)

    return (
        distances / max_distance
        + np.abs(time_deltas) / time_denominator
    )


def match_weather(
    csv_path: str | Path,
    latitude: float,
    longitude: float,
    timestamp_utc: str,
    config: WeatherMatchConfig | None = None,
) -> dict[str, Any]:
    """Match an incident to a validated, unambiguous weather record.

    Conflicting duplicate observations are never selected arbitrarily.

    If a conflicting candidate is at least as good as the best
    unambiguous candidate, matching is reported as ambiguous_data.

    Positive signed time difference means the observation is after
    the incident timestamp.
    """

    config = config or WeatherMatchConfig()

    _validate_config(config)

    try:
        latitude = float(latitude)
        longitude = float(longitude)

    except (TypeError, ValueError):

        return {
            "status": "invalid_input",
            "reason": "Incident coordinates must be numeric.",
        }

    if (
        not np.isfinite(latitude)
        or not np.isfinite(longitude)
        or not -90 <= latitude <= 90
        or not -180 <= longitude <= 180
    ):

        return {
            "status": "invalid_input",
            "reason": "Incident coordinates are invalid WGS84 values.",
        }

    incident_time = pd.to_datetime(
        timestamp_utc,
        utc=True,
        errors="coerce",
    )

    if pd.isna(incident_time):

        return {
            "status": "invalid_input",
            "reason": "Incident timestamp is invalid.",
        }

    frame, report = validate_wind_grid(csv_path)

    duplicate_audit = report["duplicate_audit"]

    validation_summary = {
        "total_rows": report["total_rows"],
        "accepted_rows": report["accepted_rows"],
        "rejected_rows": report["rejected_rows"],
        "validation_counts": report["validation_counts"],
        "duplicate_audit": {
            "duplicate_groups": duplicate_audit["duplicate_groups"],
            "exact_duplicate_groups": duplicate_audit["exact_duplicate_groups"],
            "conflicting_duplicate_groups": duplicate_audit["conflicting_duplicate_groups"],
            "conflicting_duplicate_rows_rejected": duplicate_audit["conflicting_duplicate_rows_rejected"],
        },
    }

    bounds = report["grid_bounds"]

    if bounds is None:

        return {
            "status": "invalid_input",
            "reason": "No valid spatial coordinates exist in the dataset.",
            "grid_validation": validation_summary,
        }

    inside_bbox = (
        bounds["min_latitude"] <= latitude <= bounds["max_latitude"]
        and bounds["min_longitude"] <= longitude <= bounds["max_longitude"]
    )

    # Bounding-box membership is descriptive, not a hard rejection.
    # Actual matching eligibility is determined by distance,
    # temporal tolerance and weather-data ambiguity.

    # Construct the ambiguous candidate table.
    ambiguous = pd.DataFrame(
        duplicate_audit["conflicting_groups"]
    )

    if not ambiguous.empty:
        ambiguous["timestamp_utc"] = pd.to_datetime(
            ambiguous["timestamp_utc"],
            utc=True,
            errors="coerce",
        )

    # Calculate accepted candidate distances and time differences.
    if not frame.empty:

        accepted_distances = _haversine_km(
            latitude,
            longitude,
            frame["latitude"].to_numpy(dtype=float),
            frame["longitude"].to_numpy(dtype=float),
        )

        accepted_signed_delta = (
            frame["timestamp_utc"] - incident_time
        ).dt.total_seconds().to_numpy() / 3600.0

        accepted_abs_delta = np.abs(
            accepted_signed_delta
        )

        accepted_direction = _time_direction_allowed(
            accepted_signed_delta,
            config.time_policy,
        )

        accepted_spatial = (
            accepted_distances <= config.max_distance_km
        )

        accepted_eligible = (
            accepted_spatial
            & (accepted_abs_delta <= config.max_time_delta_hours)
            & accepted_direction
        )

    else:

        accepted_distances = np.array([])
        accepted_signed_delta = np.array([])
        accepted_abs_delta = np.array([])
        accepted_spatial = np.array([], dtype=bool)
        accepted_eligible = np.array([], dtype=bool)

    # Calculate ambiguous candidate distances and times.
    if not ambiguous.empty:

        ambiguous_distances = _haversine_km(
            latitude,
            longitude,
            ambiguous["latitude"].to_numpy(dtype=float),
            ambiguous["longitude"].to_numpy(dtype=float),
        )

        ambiguous_signed_delta = (
            ambiguous["timestamp_utc"] - incident_time
        ).dt.total_seconds().to_numpy() / 3600.0

        ambiguous_abs_delta = np.abs(
            ambiguous_signed_delta
        )

        ambiguous_direction = _time_direction_allowed(
            ambiguous_signed_delta,
            config.time_policy,
        )

        ambiguous_spatial = (
            ambiguous_distances <= config.max_distance_km
        )

        ambiguous_eligible = (
            ambiguous_spatial
            & (ambiguous_abs_delta <= config.max_time_delta_hours)
            & ambiguous_direction
        )

    else:

        ambiguous_distances = np.array([])
        ambiguous_signed_delta = np.array([])
        ambiguous_abs_delta = np.array([])
        ambiguous_spatial = np.array([], dtype=bool)
        ambiguous_eligible = np.array([], dtype=bool)

    def ambiguous_result(
        indices: np.ndarray,
        reason: str,
    ) -> dict[str, Any]:

        details = []

        for index in indices:

            item = ambiguous.iloc[int(index)]

            details.append({
                "grid_id": item["grid_id"],
                "timestamp_utc": (
                    item["timestamp_utc"]
                    .isoformat()
                    .replace("+00:00", "Z")
                ),
                "distance_km": round(
                    float(ambiguous_distances[index]), 3
                ),
                "time_delta_hours": round(
                    float(ambiguous_abs_delta[index]), 3
                ),
                "source_row_numbers": item["source_row_numbers"],
                "conflicting_fields": item["conflicting_fields"],
            })

        return {
            "status": "ambiguous_data",
            "reason": reason,
            "ambiguous_candidates": details,
            "matching_method": (
                "ambiguous_grid_timestamp_records_excluded"
            ),
            "grid_validation": validation_summary,
            "source_type": "organizer_simulation_grid",
        }

    # No acceptable unambiguous candidates.
    if not accepted_eligible.any():

        if ambiguous_eligible.any():

            return ambiguous_result(
                np.flatnonzero(ambiguous_eligible),
                "Weather candidates within the configured "
                "spatiotemporal tolerances contain conflicting "
                "records. No arbitrary observation was selected.",
            )

        if accepted_spatial.any() or ambiguous_spatial.any():

            return {
                "status": "time_unavailable",
                "reason": (
                    "Spatial coverage exists, but no unambiguous "
                    "weather observation satisfies the temporal policy."
                ),
                "time_policy": config.time_policy,
                "grid_validation": validation_summary,
                "source_type": "organizer_simulation_grid",
            }

        return {
            "status": "out_of_coverage",
            "reason": (
                "No unambiguous grid observation is within "
                "the configured spatial tolerance."
            ),
            "nearest_grid_distance_km": (
                round(float(accepted_distances.min()), 3)
                if len(accepted_distances)
                else None
            ),
            "max_distance_km": config.max_distance_km,
            "grid_validation": validation_summary,
            "source_type": "organizer_simulation_grid",
        }

    # Rank valid observations.
    accepted_indices = np.flatnonzero(
        accepted_eligible
    )

    accepted_scores = _candidate_score(
        accepted_distances[accepted_eligible],
        accepted_abs_delta[accepted_eligible],
        config.max_distance_km,
        config.max_time_delta_hours,
    )

    best_accepted_position = int(
        np.argmin(accepted_scores)
    )

    chosen_idx = int(
        accepted_indices[best_accepted_position]
    )

    best_accepted_score = float(
        accepted_scores[best_accepted_position]
    )

    # Do not choose a valid observation if a conflicting
    # observation has an equal or better matching score.
    if ambiguous_eligible.any():

        ambiguous_indices = np.flatnonzero(
            ambiguous_eligible
        )

        ambiguous_scores = _candidate_score(
            ambiguous_distances[ambiguous_eligible],
            ambiguous_abs_delta[ambiguous_eligible],
            config.max_distance_km,
            config.max_time_delta_hours,
        )

        best_ambiguous_position = int(
            np.argmin(ambiguous_scores)
        )

        best_ambiguous_score = float(
            ambiguous_scores[best_ambiguous_position]
        )

        if best_ambiguous_score <= best_accepted_score + 1e-12:

            return ambiguous_result(
                ambiguous_indices,
                "The best matching weather candidate is "
                "a conflicting grid/time observation. "
                "A less suitable record was not substituted.",
            )

    row = frame.iloc[chosen_idx]

    spatial_node_count = int(
        frame[
            ["latitude", "longitude"]
        ].drop_duplicates().shape[0]
    )

    return {
        "status": "matched",
        "source_type": "organizer_simulation_grid",
        "grid_id": str(row["grid_id"]),
        "source_file": str(row["source_file"]),
        "matched_at_utc": (
            row["timestamp_utc"]
            .isoformat()
            .replace("+00:00", "Z")
        ),
        "grid_latitude": float(row["latitude"]),
        "grid_longitude": float(row["longitude"]),
        "distance_km": round(
            float(accepted_distances[chosen_idx]), 3
        ),
        "time_delta_hours": round(
            float(accepted_abs_delta[chosen_idx]), 3
        ),
        "time_delta_hours_signed": round(
            float(accepted_signed_delta[chosen_idx]), 3
        ),
        "time_policy": config.time_policy,
        "wind_speed_kmh": float(row["wind_speed_kmh"]),
        "wind_bearing_deg": float(row["wind_bearing_deg"]),
        "terrain_slope_deg": float(row["terrain_slope_deg"]),
        "fuel_dryness_index": float(row["fuel_dryness_index"]),
        "matching_method": (
            "nearest_unambiguous_grid_record_within_"
            "spatiotemporal_tolerances"
        ),
        "ambiguous_candidates_within_tolerance": int(
            ambiguous_eligible.sum()
        ),
        "grid_validation": validation_summary,
        "inside_grid_bbox": bool(inside_bbox),
        "coverage_note": (
            "Inside the rectangular grid bounding box."
            if inside_bbox
            else "Outside rectangular bounds; matched only because an unambiguous node met the configured distance and time tolerances."
        ),
        "spatial_node_count": spatial_node_count,
        "grid_resolution_warning": (
            "Organizer simulation-grid values are coarse inputs, "
            "not locally measured weather. Nearest-node matching "
            "does not constitute spatial interpolation."
        ),
    }
