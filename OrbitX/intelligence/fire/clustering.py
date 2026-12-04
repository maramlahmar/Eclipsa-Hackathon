"""P01 FireFingerprint - DBSCAN spatial clustering sensitivity experiment.

This module implements Phase 2 of P01: a reproducible Haversine DBSCAN
sensitivity experiment over organizer FIRMS thermal observations.

It reuses Phase 1 validation from :mod:`intelligence.fire.organizer` and does
not modify raw or normalized organizer inputs. All clustering is experimental:
clusters are candidate thermal groupings, never confirmed wildfire incidents.
"""

from __future__ import annotations

import csv
import hashlib
import json
import logging
import math
import os
import tempfile
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import pandas as pd

from .organizer import (
    ALGERIA_REFERENCE_BBOX,
    ALGERIA_REFERENCE_BBOX_NOTE,
    ORGANIZER_COLUMNS,
    STATUS_INVALID,
    STATUS_REJECTED,
    STATUS_VALID,
    STATUS_INVESTIGATION,
    OrganizerFirmsValidator,
    ValidatedFrame,
)

LOGGER = logging.getLogger(__name__)

# Earth mean radius (IUGG) in kilometers, as documented in sklearn examples and
# common geodesy references. Used only to convert km eps to radians for the
# haversine metric.
EARTH_RADIUS_KM: float = 6371.0088

DEFAULT_EPS_KM: tuple[float, ...] = (2.0, 5.0, 10.0)
DEFAULT_MIN_SAMPLES: tuple[int, ...] = (2, 3, 5)
DEFAULT_TEMPORAL_WINDOWS_HOURS: tuple[int, ...] = (1, 3, 6, 24)

EXCLUSION_INVALID_COORDINATES = "invalid_coordinates"
EXCLUSION_INVALID_TIMESTAMP = "invalid_timestamp"
EXCLUSION_CONFLICTING_DUPLICATE_PAYLOAD = "conflicting_duplicate_payload"
EXCLUSION_NON_CANONICAL_DUPLICATE = "non_canonical_duplicate"

_PAYLOAD_COLUMNS: tuple[str, ...] = tuple(
    column for column in ORGANIZER_COLUMNS if column != "source_row_number"
)


@dataclass(frozen=True, slots=True)
class ExperimentConfig:
    """One DBSCAN sensitivity configuration."""

    eps_km: float
    min_samples: int
    temporal_window_hours: int

    @property
    def config_id(self) -> str:
        eps_text = format_float(self.eps_km)
        return (
            f"eps{eps_text}km_ms{self.min_samples}_win{self.temporal_window_hours}h"
        )

    @property
    def eps_rad(self) -> float:
        return km_to_radians(self.eps_km, EARTH_RADIUS_KM)


@dataclass(slots=True)
class PreparedObservation:
    """Canonical observation eligible or ineligible for spatial clustering."""

    detection_id: str
    source_file: str
    source_row_number: int
    source_row_numbers_all: tuple[int, ...]
    duplicate_group_id: str | None
    duplicate_group_size: int
    is_canonical_duplicate_record: bool
    duplicate_payload_conflict: bool
    acq_datetime_utc: str | None
    acq_datetime: pd.Timestamp | None
    latitude: float | None
    longitude: float | None
    frp_mw: float | None
    frp_raw: str
    confidence_raw: str
    confidence_class: str
    confidence_score: int | None
    satellite: str
    daynight: str
    is_valid_contract: str
    quality_flags: str
    validation_status: str
    validation_hard_issues: str
    validation_investigation_issues: str
    outside_algeria_reference_bbox: bool
    clustering_eligible: bool
    exclusion_reason: str | None


def format_float(value: float) -> str:
    """Format a float for stable IDs/file names."""
    if float(value).is_integer():
        return str(int(value))
    return str(value).replace(".", "p")


def km_to_radians(distance_km: float, earth_radius_km: float = EARTH_RADIUS_KM) -> float:
    """Convert a great-circle distance in kilometers to radians."""
    if earth_radius_km <= 0:
        raise ValueError("earth_radius_km must be > 0")
    if distance_km < 0:
        raise ValueError("distance_km must be >= 0")
    return float(distance_km) / float(earth_radius_km)


def haversine_km(
    lat1: float, lon1: float, lat2: float, lon2: float, *, earth_radius_km: float = EARTH_RADIUS_KM
) -> float:
    """Return Haversine great-circle distance in kilometers.

    Coordinates are expected in decimal degrees.
    """
    lat1_r, lon1_r, lat2_r, lon2_r = map(math.radians, [lat1, lon1, lat2, lon2])
    dlat = lat2_r - lat1_r
    dlon = lon2_r - lon1_r
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1_r) * math.cos(lat2_r) * math.sin(dlon / 2) ** 2
    )
    c = 2 * math.asin(min(1.0, math.sqrt(a)))
    return earth_radius_km * c


def build_experiment_configs(
    eps_km_values: Iterable[float] = DEFAULT_EPS_KM,
    min_samples_values: Iterable[int] = DEFAULT_MIN_SAMPLES,
    temporal_window_hours_values: Iterable[int] = DEFAULT_TEMPORAL_WINDOWS_HOURS,
) -> list[ExperimentConfig]:
    """Build the Cartesian product of experiment configurations."""
    configs = [
        ExperimentConfig(float(eps), int(ms), int(win))
        for eps in eps_km_values
        for ms in min_samples_values
        for win in temporal_window_hours_values
    ]
    if not configs:
        raise ValueError("at least one experiment configuration is required")
    return configs

def _parse_utc_timestamp(value: str | None) -> pd.Timestamp | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        ts = pd.to_datetime(text, utc=True, errors="raise", format="%Y-%m-%dT%H:%M:%SZ")
    except Exception:
        try:
            ts = pd.to_datetime(text, utc=True, errors="coerce")
        except Exception:
            return None
    if pd.isna(ts):
        return None
    return pd.Timestamp(ts).tz_convert("UTC")


def _safe_float(value: Any) -> float | None:
    if value is None:
        return None
    text = str(value).strip()
    if text == "" or text.lower() in {"nan", "none", "null"}:
        return None
    try:
        num = float(text)
    except Exception:
        return None
    if not math.isfinite(num):
        return None
    return num


def _safe_int(value: Any) -> int | None:
    num = _safe_float(value)
    if num is None:
        return None
    if not num.is_integer():
        return None
    return int(num)


def _is_outside_reference_bbox(lat: float, lon: float, bbox: tuple[float, float, float, float]) -> bool:
    min_lon, min_lat, max_lon, max_lat = bbox
    return not (min_lon <= lon <= max_lon and min_lat <= lat <= max_lat)


def inspect_duplicate_groups(frame: pd.DataFrame) -> pd.DataFrame:
    """Inspect duplicate detection_id groups and verify payload identity.

    Returns one row per duplicate group with payload identity information.
    """
    payload_cols = list(_PAYLOAD_COLUMNS)
    dup = frame[frame.duplicated("detection_id", keep=False)].copy()
    if dup.empty:
        return pd.DataFrame(
            columns=[
                "detection_id",
                "group_size",
                "source_row_numbers",
                "canonical_source_row_number",
                "payload_identical",
                "conflicting_columns",
                "payload_sha256_canonical",
            ]
        )

    rows: list[dict[str, Any]] = []
    for detection_id, group in dup.groupby("detection_id", sort=True):
        group_sorted = group.sort_values(
            by="source_row_number",
            key=lambda s: pd.to_numeric(s, errors="coerce"),
        )
        payload_nunique = group_sorted[payload_cols].nunique(dropna=False)
        conflicting_columns = payload_nunique[payload_nunique > 1].index.tolist()
        canonical = group_sorted.iloc[0]
        payload_text = "\u001f".join(str(canonical[col]) for col in payload_cols)
        rows.append(
            {
                "detection_id": str(detection_id),
                "group_size": int(len(group_sorted)),
                "source_row_numbers": "|".join(
                    str(int(_safe_int(v) or 0)) for v in group_sorted["source_row_number"]
                ),
                "canonical_source_row_number": int(_safe_int(canonical["source_row_number"]) or 0),
                "payload_identical": len(conflicting_columns) == 0,
                "conflicting_columns": "|".join(conflicting_columns),
                "payload_sha256_canonical": hashlib.sha256(
                    payload_text.encode("utf-8")
                ).hexdigest(),
            }
        )
    return pd.DataFrame(rows)

def prepare_canonical_observations(
    validated: ValidatedFrame,
    *,
    reference_bbox: tuple[float, float, float, float] | None = ALGERIA_REFERENCE_BBOX,
) -> tuple[list[PreparedObservation], pd.DataFrame, pd.DataFrame]:
    """Build canonical observations and traceability from a validated frame.

    Returns:
        canonical_observations: one PreparedObservation per canonical record
            (including excluded canonical records, with exclusion reasons).
        traceability: mapping from every original row to its canonical record.
        duplicate_inspection: per-duplicate-group payload identity report.
    """
    frame = validated.frame.copy()
    duplicate_inspection = inspect_duplicate_groups(frame)
    conflict_ids = set(
        duplicate_inspection.loc[
            ~duplicate_inspection["payload_identical"].astype(bool), "detection_id"
        ].astype(str)
    )

    # Build traceability for every original row.
    trace_rows: list[dict[str, Any]] = []
    canonical_obs: list[PreparedObservation] = []

    # Group by detection_id for canonicalization.
    # We preserve all original rows in traceability.
    grouped = frame.groupby("detection_id", sort=False, dropna=False)
    for detection_id_raw, group in grouped:
        detection_id = str(detection_id_raw)
        group_sorted = group.sort_values(
            by="source_row_number",
            key=lambda s: pd.to_numeric(s, errors="coerce"),
        )
        group_size = len(group_sorted)
        is_duplicate_group = group_size > 1
        has_conflict = detection_id in conflict_ids
        duplicate_group_id = f"dup:{detection_id}" if is_duplicate_group else None

        source_row_numbers_all = tuple(
            int(v)
            for v in pd.to_numeric(group_sorted["source_row_number"], errors="coerce")
            .fillna(-1)
            .astype(int)
            .tolist()
        )

        if is_duplicate_group and not has_conflict:
            # One deterministic canonical observation per verified identical group.
            canonical_row = group_sorted.iloc[0]
            canonical_source_row = int(_safe_int(canonical_row["source_row_number"]) or -1)
            canonical_key = f"{detection_id}::{canonical_source_row}"
            for _, row in group_sorted.iterrows():
                srn = int(_safe_int(row["source_row_number"]) or -1)
                is_canonical = srn == canonical_source_row
                trace_rows.append(
                    {
                        "duplicate_group_id": duplicate_group_id,
                        "detection_id": detection_id,
                        "source_file": str(row.get("source_file", "")),
                        "source_row_number": srn,
                        "canonical_observation_key": canonical_key,
                        "canonical_detection_id": detection_id,
                        "canonical_source_row_number": canonical_source_row,
                        "is_canonical": is_canonical,
                        "duplicate_group_size": group_size,
                        "duplicate_payload_identical": True,
                        "duplicate_payload_conflict": False,
                        "included_in_clustering_as_separate_row": False,
                        "exclusion_reason": None if is_canonical else EXCLUSION_NON_CANONICAL_DUPLICATE,
                    }
                )
            canonical_obs.append(
                _row_to_prepared_observation(
                    canonical_row,
                    duplicate_group_id=duplicate_group_id,
                    duplicate_group_size=group_size,
                    is_canonical_duplicate_record=True,
                    duplicate_payload_conflict=False,
                    source_row_numbers_all=source_row_numbers_all,
                    reference_bbox=reference_bbox,
                )
            )
        else:
            # No duplicate group, or conflicting duplicate group: keep rows.
            # Conflicting duplicates are flagged but not silently discarded.
            for _, row in group_sorted.iterrows():
                srn = int(_safe_int(row["source_row_number"]) or -1)
                canonical_key = f"{detection_id}::{srn}"
                trace_rows.append(
                    {
                        "duplicate_group_id": duplicate_group_id,
                        "detection_id": detection_id,
                        "source_file": str(row.get("source_file", "")),
                        "source_row_number": srn,
                        "canonical_observation_key": canonical_key,
                        "canonical_detection_id": detection_id,
                        "canonical_source_row_number": srn,
                        "is_canonical": True,
                        "duplicate_group_size": group_size,
                        "duplicate_payload_identical": not has_conflict if is_duplicate_group else True,
                        "duplicate_payload_conflict": has_conflict,
                        "included_in_clustering_as_separate_row": has_conflict,
                        "exclusion_reason": None,
                    }
                )
                obs = _row_to_prepared_observation(
                    row,
                    duplicate_group_id=duplicate_group_id,
                    duplicate_group_size=group_size,
                    is_canonical_duplicate_record=not has_conflict,
                    duplicate_payload_conflict=has_conflict,
                    source_row_numbers_all=source_row_numbers_all if is_duplicate_group else (srn,),
                    reference_bbox=reference_bbox,
                )
                if has_conflict:
                    # Flag for investigation; do not silently discard.
                    issues = obs.validation_investigation_issues
                    flag = "duplicate_payload_conflict"
                    if flag not in issues.split(";"):
                        obs.validation_investigation_issues = (
                            ";".join(sorted([i for i in issues.split(";") if i] + [flag]))
                        )
                        if obs.validation_status == STATUS_VALID:
                            obs.validation_status = STATUS_INVESTIGATION
                canonical_obs.append(obs)

    traceability = pd.DataFrame(trace_rows)
    return canonical_obs, traceability, duplicate_inspection

def _row_to_prepared_observation(
    row: pd.Series,
    *,
    duplicate_group_id: str | None,
    duplicate_group_size: int,
    is_canonical_duplicate_record: bool,
    duplicate_payload_conflict: bool,
    source_row_numbers_all: tuple[int, ...],
    reference_bbox: tuple[float, float, float, float] | None,
) -> PreparedObservation:
    detection_id = str(row.get("detection_id", "")).strip()
    source_file = str(row.get("source_file", "")).strip()
    source_row_number = int(_safe_int(row.get("source_row_number")) or -1)

    lat = _safe_float(row.get("latitude"))
    lon = _safe_float(row.get("longitude"))
    ts_raw = str(row.get("acq_datetime_utc", "")).strip()
    ts = _parse_utc_timestamp(ts_raw)

    coords_valid = (
        lat is not None
        and lon is not None
        and math.isfinite(lat)
        and math.isfinite(lon)
        and -90.0 <= lat <= 90.0
        and -180.0 <= lon <= 180.0
    )
    ts_valid = ts is not None

    exclusion_reason = None
    if not coords_valid:
        exclusion_reason = EXCLUSION_INVALID_COORDINATES
    elif not ts_valid:
        exclusion_reason = EXCLUSION_INVALID_TIMESTAMP

    frp_raw = str(row.get("frp_mw", "")).strip()
    frp_val = _safe_float(frp_raw)

    conf_raw = str(row.get("confidence_raw", "")).strip()
    conf_class = str(row.get("confidence_class", "")).strip().lower()
    conf_score = _safe_int(row.get("confidence_score"))
    satellite = str(row.get("satellite", "")).strip()
    daynight = str(row.get("daynight", "")).strip().upper()
    is_valid_contract = str(row.get("is_valid", "")).strip()
    quality_flags = str(row.get("quality_flags", "")).strip()
    validation_status = str(row.get("validation_status", "")).strip() or STATUS_INVESTIGATION
    validation_hard_issues = str(row.get("validation_hard_issues", "")).strip()
    validation_investigation_issues = str(row.get("validation_investigation_issues", "")).strip()

    outside_bbox = False
    if coords_valid and reference_bbox is not None:
        outside_bbox = _is_outside_reference_bbox(float(lat), float(lon), reference_bbox)

    return PreparedObservation(
        detection_id=detection_id,
        source_file=source_file,
        source_row_number=source_row_number,
        source_row_numbers_all=source_row_numbers_all,
        duplicate_group_id=duplicate_group_id,
        duplicate_group_size=duplicate_group_size,
        is_canonical_duplicate_record=is_canonical_duplicate_record,
        duplicate_payload_conflict=duplicate_payload_conflict,
        acq_datetime_utc=ts.strftime("%Y-%m-%dT%H:%M:%SZ") if ts is not None else (ts_raw or None),
        acq_datetime=ts,
        latitude=float(lat) if lat is not None else None,
        longitude=float(lon) if lon is not None else None,
        frp_mw=frp_val,
        frp_raw=frp_raw,
        confidence_raw=conf_raw,
        confidence_class=conf_class,
        confidence_score=conf_score,
        satellite=satellite,
        daynight=daynight,
        is_valid_contract=is_valid_contract,
        quality_flags=quality_flags,
        validation_status=validation_status,
        validation_hard_issues=validation_hard_issues,
        validation_investigation_issues=validation_investigation_issues,
        outside_algeria_reference_bbox=outside_bbox,
        clustering_eligible=exclusion_reason is None,
        exclusion_reason=exclusion_reason,
    )

def temporal_window_start(ts: pd.Timestamp, window_hours: int) -> pd.Timestamp:
    """Return fixed UTC window start anchored to 00:00 UTC.

    Windows are [start, start+window_hours) in UTC.
    """
    if ts.tzinfo is None:
        ts = ts.tz_localize("UTC")
    else:
        ts = ts.tz_convert("UTC")
    if window_hours <= 0:
        raise ValueError("window_hours must be > 0")
    day_start = ts.normalize()  # 00:00:00 UTC
    hours_since_day_start = (ts - day_start).total_seconds() / 3600.0
    # Handle exact boundary: timestamps exactly at window end belong to next window
    # by the [start, end) rule, but floor gives the correct start for < end.
    bucket = int(math.floor(hours_since_day_start / window_hours))
    # Guard for 24:00-like edge (should not happen with normalize), and clamp.
    if window_hours == 24:
        bucket = 0
    start = day_start + pd.Timedelta(hours=bucket * window_hours)
    # If timestamp is exactly at start+window (rare float case), push to next.
    end = start + pd.Timedelta(hours=window_hours)
    if ts >= end:
        start = end
        end = start + pd.Timedelta(hours=window_hours)
    return start


def temporal_window_id(start: pd.Timestamp, window_hours: int) -> str:
    start_utc = start.tz_convert("UTC")
    end_utc = start_utc + pd.Timedelta(hours=window_hours)
    return (
        f"win{window_hours}h_{start_utc.strftime('%Y%m%dT%H%M%SZ')}_"
        f"{end_utc.strftime('%Y%m%dT%H%M%SZ')}"
    )


def temporal_window_bounds(ts: pd.Timestamp, window_hours: int) -> tuple[pd.Timestamp, pd.Timestamp, str]:
    start = temporal_window_start(ts, window_hours)
    end = start + pd.Timedelta(hours=window_hours)
    return start, end, temporal_window_id(start, window_hours)

def _centroid_lat_lon(lats: np.ndarray, lons: np.ndarray) -> tuple[float, float]:
    """Simple arithmetic centroid in degrees.

    Adequate for small local clusters; documented in report as degree mean.
    """
    return float(np.mean(lats)), float(np.mean(lons))


def _max_distance_from_centroid_km(
    lats: np.ndarray, lons: np.ndarray, clat: float, clon: float, earth_radius_km: float = EARTH_RADIUS_KM
) -> float:
    max_d = 0.0
    for lat, lon in zip(lats.tolist(), lons.tolist()):
        d = haversine_km(float(lat), float(lon), clat, clon, earth_radius_km=earth_radius_km)
        if d > max_d:
            max_d = d
    return float(max_d)


def _haversine_distance_rad_matrix(coords_rad: np.ndarray) -> np.ndarray:
    """Pairwise haversine distances in radians for [lat, lon] radians."""
    lat = coords_rad[:, 0]
    lon = coords_rad[:, 1]
    dlat = lat[:, None] - lat[None, :]
    dlon = lon[:, None] - lon[None, :]
    a = np.sin(dlat / 2.0) ** 2 + np.cos(lat[:, None]) * np.cos(lat[None, :]) * np.sin(dlon / 2.0) ** 2
    a = np.clip(a, 0.0, 1.0)
    return 2.0 * np.arcsin(np.sqrt(a))


def _haversine_neighbors(coords_rad: np.ndarray, idx: int, eps_rad: float) -> np.ndarray:
    """Neighbor indices within eps_rad for point idx."""
    lat = coords_rad[:, 0]
    lon = coords_rad[:, 1]
    dlat = lat - lat[idx]
    dlon = lon - lon[idx]
    a = np.sin(dlat / 2.0) ** 2 + math.cos(float(lat[idx])) * np.cos(lat) * np.sin(dlon / 2.0) ** 2
    a = np.clip(a, 0.0, 1.0)
    d = 2.0 * np.arcsin(np.sqrt(a))
    return np.flatnonzero(d <= eps_rad)


def run_dbscan_window(
    observations: list[PreparedObservation],
    *,
    eps_km: float,
    min_samples: int,
    earth_radius_km: float = EARTH_RADIUS_KM,
) -> np.ndarray:
    """Run Haversine DBSCAN on eligible observations.

    Uses a pure-numpy Haversine DBSCAN implementation for portability.
    Coordinates are converted to [latitude, longitude] radians and eps is
    converted from kilometers to radians via earth_radius_km.

    Returns:
        labels array of shape (n,), with -1 for noise.
    """
    if not observations:
        return np.array([], dtype=int)
    coords_deg = np.array(
        [[obs.latitude, obs.longitude] for obs in observations], dtype=float
    )
    # Haversine expects [latitude, longitude] in radians.
    coords_rad = np.radians(coords_deg)
    eps_rad = km_to_radians(eps_km, earth_radius_km=earth_radius_km)

    n = len(observations)
    labels = np.full(n, -1, dtype=int)
    visited = np.zeros(n, dtype=bool)
    clustered = np.zeros(n, dtype=bool)
    cluster_id = 0

    # Use per-point neighbor queries to avoid large O(n^2) matrix allocations
    # across many config/window combinations.
    use_matrix = False
    dist_matrix = None

    for i in range(n):
        if visited[i]:
            continue
        visited[i] = True
        if use_matrix:
            neighbors = np.flatnonzero(dist_matrix[i] <= eps_rad)
        else:
            neighbors = _haversine_neighbors(coords_rad, i, eps_rad)
        if neighbors.size < min_samples:
            labels[i] = -1
            continue

        labels[i] = cluster_id
        clustered[i] = True
        seeds = neighbors.tolist()
        seed_set = set(seeds)
        j = 0
        while j < len(seeds):
            p = seeds[j]
            j += 1
            if not visited[p]:
                visited[p] = True
                if use_matrix:
                    p_neighbors = np.flatnonzero(dist_matrix[p] <= eps_rad)
                else:
                    p_neighbors = _haversine_neighbors(coords_rad, p, eps_rad)
                if p_neighbors.size >= min_samples:
                    for nb in p_neighbors.tolist():
                        if nb not in seed_set:
                            seed_set.add(nb)
                            seeds.append(nb)
            if not clustered[p]:
                clustered[p] = True
                labels[p] = cluster_id
        cluster_id += 1

    return labels.astype(int)

def _obs_to_assignment_base(obs: PreparedObservation) -> dict[str, Any]:
    return {
        "detection_id": obs.detection_id,
        "source_file": obs.source_file,
        "source_row_number": obs.source_row_number,
        "source_row_numbers_all": "|".join(str(x) for x in obs.source_row_numbers_all),
        "duplicate_group_id": obs.duplicate_group_id or "",
        "duplicate_group_size": obs.duplicate_group_size,
        "is_canonical_duplicate_record": obs.is_canonical_duplicate_record,
        "duplicate_payload_conflict": obs.duplicate_payload_conflict,
        "validation_status": obs.validation_status,
        "validation_hard_issues": obs.validation_hard_issues,
        "validation_investigation_issues": obs.validation_investigation_issues,
        "quality_flags": obs.quality_flags,
        "is_valid_contract": obs.is_valid_contract,
        "latitude": obs.latitude,
        "longitude": obs.longitude,
        "acq_datetime_utc": obs.acq_datetime_utc or "",
        "frp_mw": obs.frp_mw,
        "frp_raw": obs.frp_raw,
        "confidence_raw": obs.confidence_raw,
        "confidence_class": obs.confidence_class,
        "confidence_score": obs.confidence_score,
        "satellite": obs.satellite,
        "daynight": obs.daynight,
        "outside_algeria_reference_bbox": obs.outside_algeria_reference_bbox,
        "clustering_eligible": obs.clustering_eligible,
        "exclusion_reason": obs.exclusion_reason or "",
    }


def _cluster_summary_row(
    *,
    config: ExperimentConfig,
    window_start: pd.Timestamp,
    window_end: pd.Timestamp,
    window_id: str,
    local_label: int,
    cluster_obs: list[PreparedObservation],
    earth_radius_km: float,
) -> dict[str, Any]:
    lats = np.array([float(o.latitude) for o in cluster_obs], dtype=float)
    lons = np.array([float(o.longitude) for o in cluster_obs], dtype=float)
    clat, clon = _centroid_lat_lon(lats, lons)
    max_dist = _max_distance_from_centroid_km(lats, lons, clat, clon, earth_radius_km=earth_radius_km)

    times = [o.acq_datetime for o in cluster_obs if o.acq_datetime is not None]
    first_ts = min(times) if times else None
    last_ts = max(times) if times else None
    temporal_span_seconds = (
        int((last_ts - first_ts).total_seconds()) if first_ts and last_ts else None
    )

    positive_frps = [float(o.frp_mw) for o in cluster_obs if o.frp_mw is not None and o.frp_mw > 0]
    missing_frp = sum(1 for o in cluster_obs if o.frp_raw == "" or o.frp_mw is None)
    negative_frp = sum(1 for o in cluster_obs if o.frp_mw is not None and o.frp_mw < 0)
    missing_conf = sum(1 for o in cluster_obs if o.confidence_raw == "" or o.confidence_class == "unknown")

    sat_counts = pd.Series([o.satellite or "" for o in cluster_obs]).value_counts().to_dict()
    dn_counts = pd.Series([o.daynight or "" for o in cluster_obs]).value_counts().to_dict()

    cluster_id = f"{config.config_id}__{window_id}__cluster_{local_label}"
    return {
        "config_id": config.config_id,
        "eps_km": config.eps_km,
        "min_samples": config.min_samples,
        "temporal_window_hours": config.temporal_window_hours,
        "window_id": window_id,
        "window_start_utc": window_start.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "window_end_utc": window_end.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "dbscan_label": local_label,
        "cluster_id": cluster_id,
        "observation_count": len(cluster_obs),
        "first_observation_utc": first_ts.strftime("%Y-%m-%dT%H:%M:%SZ") if first_ts else "",
        "last_observation_utc": last_ts.strftime("%Y-%m-%dT%H:%M:%SZ") if last_ts else "",
        "temporal_span_seconds": temporal_span_seconds,
        "centroid_latitude": clat,
        "centroid_longitude": clon,
        "bbox_min_latitude": float(np.min(lats)),
        "bbox_min_longitude": float(np.min(lons)),
        "bbox_max_latitude": float(np.max(lats)),
        "bbox_max_longitude": float(np.max(lons)),
        "max_distance_from_centroid_km": max_dist,
        "investigation_required_count": sum(1 for o in cluster_obs if o.validation_status == STATUS_INVESTIGATION),
        "missing_frp_count": missing_frp,
        "negative_frp_sentinel_count": negative_frp,
        "missing_confidence_count": missing_conf,
        "satellite_distribution_json": json.dumps(sat_counts, ensure_ascii=False, sort_keys=True),
        "daynight_distribution_json": json.dumps(dn_counts, ensure_ascii=False, sort_keys=True),
        "outside_reference_bbox_count": sum(1 for o in cluster_obs if o.outside_algeria_reference_bbox),
        "positive_frp_count": len(positive_frps),
        "positive_frp_min": float(np.min(positive_frps)) if positive_frps else None,
        "positive_frp_median": float(np.median(positive_frps)) if positive_frps else None,
        "positive_frp_max": float(np.max(positive_frps)) if positive_frps else None,
        "positive_frp_mean": float(np.mean(positive_frps)) if positive_frps else None,
    }

def _window_info_for_obs(obs: PreparedObservation, window_hours: int) -> tuple[str, str, str]:
    if obs.acq_datetime is None:
        return "", "", ""
    start, end, wid = temporal_window_bounds(obs.acq_datetime, window_hours)
    return wid, start.strftime("%Y-%m-%dT%H:%M:%SZ"), end.strftime("%Y-%m-%dT%H:%M:%SZ")


def run_sensitivity_experiment(
    canonical_observations: list[PreparedObservation],
    *,
    configs: list[ExperimentConfig] | None = None,
    earth_radius_km: float = EARTH_RADIUS_KM,
    assignments_path: Path | str | None = None,
) -> dict[str, Any]:
    """Run the full DBSCAN sensitivity experiment.

    Returns a dict with keys: config_summaries, cluster_summaries, assignments_path,
    assignment_count. If assignments_path is provided, assignments are streamed to CSV.
    """
    if configs is None:
        configs = build_experiment_configs()
    configs = list(configs)

    eligible = [o for o in canonical_observations if o.clustering_eligible]
    excluded = [o for o in canonical_observations if not o.clustering_eligible]

    # Precompute windows per window size for eligible observations.
    window_cache: dict[int, dict[int, tuple[str, str, str]]] = {}
    for win_h in sorted({c.temporal_window_hours for c in configs}):
        cache: dict[int, tuple[str, str, str]] = {}
        for obs in eligible:
            cache[obs.source_row_number] = _window_info_for_obs(obs, win_h)
        window_cache[win_h] = cache

    config_summaries: list[dict[str, Any]] = []
    cluster_summaries: list[dict[str, Any]] = []

    assignment_count = 0
    writer = None
    fhandle = None
    tmp_path = None
    out_path = Path(assignments_path) if assignments_path is not None else None
    if out_path is not None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        fhandle = tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="", dir=out_path.parent, delete=False, suffix=".tmp"
        )
        tmp_path = Path(fhandle.name)
        fieldnames = None

    try:
        for config in configs:
            LOGGER.info("Running config %s", config.config_id)
            win_cache = window_cache[config.temporal_window_hours]

            # Group eligible observations by window id.
            windows: dict[str, list[PreparedObservation]] = {}
            window_bounds: dict[str, tuple[str, str]] = {}
            for obs in eligible:
                wid, ws, we = win_cache[obs.source_row_number]
                windows.setdefault(wid, []).append(obs)
                window_bounds[wid] = (ws, we)

            # Deterministic window ordering.
            ordered_window_ids = sorted(windows.keys())

            total_clustered = 0
            total_noise = 0
            cluster_sizes: list[int] = []
            windows_with_clusters = 0

            for wid in ordered_window_ids:
                win_obs = windows[wid]
                ws_str, we_str = window_bounds[wid]
                labels = run_dbscan_window(
                    win_obs,
                    eps_km=config.eps_km,
                    min_samples=config.min_samples,
                    earth_radius_km=earth_radius_km,
                )
                # Cluster summaries
                unique_labels = sorted(set(int(l) for l in labels if int(l) >= 0))
                if unique_labels:
                    windows_with_clusters += 1
                for lab in unique_labels:
                    members = [o for o, l in zip(win_obs, labels.tolist()) if int(l) == lab]
                    cluster_sizes.append(len(members))
                    ws_ts = pd.to_datetime(ws_str, utc=True)
                    we_ts = pd.to_datetime(we_str, utc=True)
                    cluster_summaries.append(
                        _cluster_summary_row(
                            config=config,
                            window_start=ws_ts,
                            window_end=we_ts,
                            window_id=wid,
                            local_label=lab,
                            cluster_obs=members,
                            earth_radius_km=earth_radius_km,
                        )
                    )

                # Assignments for eligible observations in this window.
                for obs, lab in zip(win_obs, labels.tolist()):
                    lab_int = int(lab)
                    is_noise = lab_int == -1
                    cluster_id = (
                        f"{config.config_id}__{wid}__cluster_{lab_int}" if lab_int >= 0 else ""
                    )
                    if is_noise:
                        total_noise += 1
                    else:
                        total_clustered += 1
                    row = _obs_to_assignment_base(obs)
                    row.update(
                        {
                            "config_id": config.config_id,
                            "eps_km": config.eps_km,
                            "min_samples": config.min_samples,
                            "temporal_window_hours": config.temporal_window_hours,
                            "window_id": wid,
                            "window_start_utc": ws_str,
                            "window_end_utc": we_str,
                            "dbscan_label": lab_int,
                            "cluster_id": cluster_id,
                            "is_noise": is_noise,
                            "is_excluded": False,
                        }
                    )
                    if fhandle is not None:
                        if fieldnames is None:
                            fieldnames = list(row.keys())
                            writer = csv.DictWriter(fhandle, fieldnames=fieldnames, lineterminator="\n")
                            writer.writeheader()
                        writer.writerow(row)
                    assignment_count += 1

            # Excluded observations: one assignment per config.
            for obs in excluded:
                wid, ws_str, we_str = _window_info_for_obs(obs, config.temporal_window_hours)
                row = _obs_to_assignment_base(obs)
                row.update(
                    {
                        "config_id": config.config_id,
                        "eps_km": config.eps_km,
                        "min_samples": config.min_samples,
                        "temporal_window_hours": config.temporal_window_hours,
                        "window_id": wid,
                        "window_start_utc": ws_str,
                        "window_end_utc": we_str,
                        "dbscan_label": "",
                        "cluster_id": "",
                        "is_noise": False,
                        "is_excluded": True,
                    }
                )
                if fhandle is not None:
                    if fieldnames is None:
                        fieldnames = list(row.keys())
                        writer = csv.DictWriter(fhandle, fieldnames=fieldnames, lineterminator="\n")
                        writer.writeheader()
                    writer.writerow(row)
                assignment_count += 1

            total_canonical = len(canonical_observations)
            # Clustered + noise should equal eligible count for this config.
            eligible_count = len(eligible)
            excluded_count = len(excluded)
            pct_clustered = (total_clustered / total_canonical * 100.0) if total_canonical else 0.0
            pct_noise = (total_noise / total_canonical * 100.0) if total_canonical else 0.0

            config_summaries.append(
                {
                    "config_id": config.config_id,
                    "eps_km": config.eps_km,
                    "min_samples": config.min_samples,
                    "temporal_window_hours": config.temporal_window_hours,
                    "eps_rad": config.eps_rad,
                    "earth_radius_km": earth_radius_km,
                    "temporal_windows_with_observations": len(ordered_window_ids),
                    "temporal_windows_with_clusters": windows_with_clusters,
                    "total_clusters": len(cluster_sizes),
                    "total_clustered_observations": total_clustered,
                    "total_noise_observations": total_noise,
                    "total_excluded_observations": excluded_count,
                    "total_canonical_observations": total_canonical,
                    "eligible_observations": eligible_count,
                    "pct_observations_clustered": pct_clustered,
                    "pct_observations_noise": pct_noise,
                    "min_cluster_size": int(min(cluster_sizes)) if cluster_sizes else 0,
                    "median_cluster_size": float(np.median(cluster_sizes)) if cluster_sizes else 0.0,
                    "max_cluster_size": int(max(cluster_sizes)) if cluster_sizes else 0,
                    "investigation_required_observations": sum(
                        1 for o in canonical_observations if o.validation_status == STATUS_INVESTIGATION
                    ),
                    "outside_reference_bbox_observations": sum(
                        1 for o in canonical_observations if o.outside_algeria_reference_bbox
                    ),
                }
            )

        if fhandle is not None:
            fhandle.close()
            fhandle = None
            os.replace(tmp_path, out_path)
            tmp_path = None
    finally:
        if fhandle is not None:
            fhandle.close()
        if tmp_path is not None and tmp_path.exists():
            tmp_path.unlink()

    return {
        "config_summaries": config_summaries,
        "cluster_summaries": cluster_summaries,
        "assignments_path": str(out_path) if out_path is not None else None,
        "assignment_count": assignment_count,
    }

def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _write_csv_atomic(frame: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", newline="", dir=path.parent, delete=False, suffix=".tmp"
    ) as tf:
        tmp = Path(tf.name)
        frame.to_csv(tf, index=False, lineterminator="\n")
    os.replace(tmp, path)


def _write_json_atomic(payload: dict[str, Any], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, delete=False, suffix=".tmp"
    ) as tf:
        tmp = Path(tf.name)
        json.dump(payload, tf, indent=2, ensure_ascii=False)
        tf.write("\n")
    os.replace(tmp, path)


def build_experiment_metadata(
    *,
    input_path: Path,
    input_sha256: str,
    configs: list[ExperimentConfig],
    earth_radius_km: float,
    reference_bbox: tuple[float, float, float, float] | None,
    duplicate_inspection: pd.DataFrame,
    traceability_path: Path | None,
    output_paths: dict[str, str],
    observation_counts: dict[str, Any],
) -> dict[str, Any]:
    conflicting = duplicate_inspection[
        ~duplicate_inspection["payload_identical"].astype(bool)
    ] if not duplicate_inspection.empty else duplicate_inspection
    sklearn_version = None
    try:
        import sklearn  # type: ignore

        sklearn_version = sklearn.__version__
    except Exception:
        sklearn_version = "unavailable"
    return {
        "experiment": "P01_FIREFINGERPRINT_DBSCAN_SENSITIVITY",
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "input_dataset_path": str(input_path),
        "input_sha256": input_sha256,
        "software_versions": {
            "python": ".".join(map(str, __import__("sys").version_info[:3])),
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "scikit_learn": sklearn_version,
            "dbscan_implementation": "pure_numpy_haversine_dbscan (sklearn DBSCAN unavailable in runtime)",
        },
        "earth_radius_km": earth_radius_km,
        "distance_metric": {
            "name": "haversine",
            "coordinate_order": "[latitude_radians, longitude_radians]",
            "eps_conversion": "eps_rad = eps_km / earth_radius_km",
            "note": "Euclidean distance on lat/lon degrees is never used.",
        },
        "parameters": {
            "eps_km": sorted({c.eps_km for c in configs}),
            "min_samples": sorted({c.min_samples for c in configs}),
            "temporal_window_hours": sorted({c.temporal_window_hours for c in configs}),
            "config_count": len(configs),
            "config_ids": [c.config_id for c in configs],
        },
        "temporal_windows": {
            "type": "fixed_non_overlapping_utc",
            "anchor": "00:00:00Z",
            "rule": "[window_start, window_start + window_hours) UTC; 24h means UTC calendar day",
            "boundary_limitation": "Detections near temporal window boundaries may be separated; no cross-window cluster merging in this phase.",
        },
        "duplicate_policy": {
            "inspection": "All duplicate detection_id groups reinspected before clustering.",
            "identical_payload_groups": int(duplicate_inspection["payload_identical"].astype(bool).sum()) if not duplicate_inspection.empty else 0,
            "conflicting_payload_groups": int(len(conflicting)),
            "conflicting_detection_ids": conflicting["detection_id"].astype(str).tolist() if not conflicting.empty else [],
            "canonical_selection": "lowest source_row_number; deterministic tie-break by source_row_number",
            "source_preservation": "No source records deleted; traceability mapping preserves all original source_row_number references.",
        },
        "observation_eligibility": {
            "clustered_if": "valid finite geographic coordinates and parseable UTC timestamp",
            "retained_with_flags": [
                "investigation_required",
                "missing_frp",
                "negative_frp_sentinel",
                "missing_confidence",
                "low_confidence",
                "UNKNOWN_satellite",
                "missing_daynight",
                "outside_algeria_reference_bbox",
            ],
            "excluded_from_spatial_clustering": [
                "invalid_coordinates",
                "invalid_timestamp",
            ],
            "excluded_recorded": True,
        },
        "reference_bbox": list(reference_bbox) if reference_bbox is not None else None,
        "reference_bbox_note": ALGERIA_REFERENCE_BBOX_NOTE if reference_bbox is not None else None,
        "observation_counts": observation_counts,
        "traceability_mapping_path": str(traceability_path) if traceability_path else None,
        "output_files": output_paths,
    }

def _df_to_markdown_table(df: pd.DataFrame, max_rows: int = 60) -> str:
    if df.empty:
        return "_No rows._"
    view = df.head(max_rows).copy()
    cols = [str(c) for c in view.columns]
    lines = [
        "| " + " | ".join(cols) + " |",
        "| " + " | ".join(["---"] * len(cols)) + " |",
    ]
    for _, row in view.iterrows():
        vals = []
        for c in cols:
            v = row[c]
            if isinstance(v, float):
                if math.isnan(v):
                    vals.append("")
                else:
                    vals.append(f"{v:.4g}")
            else:
                vals.append(str(v))
        lines.append("| " + " | ".join(vals) + " |")
    if len(df) > max_rows:
        lines.append(f"\n_... {len(df) - max_rows} more rows omitted from table ..._")
    return "\n".join(lines)


def build_sensitivity_report(
    *,
    metadata: dict[str, Any],
    config_summary: pd.DataFrame,
    cluster_summary: pd.DataFrame,
    duplicate_inspection: pd.DataFrame,
    observation_counts: dict[str, Any],
) -> str:
    lines: list[str] = []
    lines.append("# P01 FireFingerprint — DBSCAN Sensitivity Report")
    lines.append("")
    lines.append("## Scope")
    lines.append("")
    lines.append(
        "This report documents Phase 2 of P01 FireFingerprint: a reproducible Haversine DBSCAN sensitivity experiment on organizer FIRMS thermal detections. "
        "Clusters are **candidate thermal groupings**, not confirmed wildfire incidents. No hypothesis scoring, incident confirmation, production alerting, or cross-window cluster merging is performed in this phase."
    )
    lines.append("")
    lines.append("## Data and Validation")
    lines.append("")
    lines.append(f"- Input dataset: `{metadata['input_dataset_path']}`")
    lines.append(f"- Input SHA-256: `{metadata['input_sha256']}`")
    lines.append(f"- Generated (UTC): `{metadata['generated_at_utc']}`")
    lines.append(f"- Earth radius: `{metadata['earth_radius_km']}` km")
    lines.append(f"- Reference bbox: `{metadata.get('reference_bbox')}` (approximate sanity check only)")
    lines.append("")
    lines.append("### Observation counts")
    lines.append("")
    for k, v in observation_counts.items():
        lines.append(f"- {k}: {v}")
    lines.append("")
    lines.append("## Haversine DBSCAN Methodology")
    lines.append("")
    lines.append("- Coordinates converted from degrees to radians using `numpy.radians`.")
    lines.append("- Coordinates passed as `[latitude_radians, longitude_radians]`.")
    lines.append("- `eps_rad = eps_km / earth_radius_km`.")
    lines.append("- Haversine DBSCAN executed with a pure-numpy implementation (scikit-learn is installed but its native extension import is blocked by application control in this runtime); Euclidean distance on lat/lon degrees is never used.")
    lines.append("- DBSCAN label `-1` is noise; noise observations are retained in assignments.")
    lines.append("")
    lines.append("## Temporal Windows")
    lines.append("")
    lines.append("- Fixed, non-overlapping UTC windows anchored to 00:00:00Z.")
    lines.append("- Window rule: `[window_start, window_start + window_hours)`.")
    lines.append("- 24-hour windows correspond to UTC calendar days.")
    lines.append("- DBSCAN is run independently within each window; no cross-window merging.")
    lines.append("- Limitation: detections near temporal boundaries may be separated.")
    lines.append("")
    lines.append("## Duplicate Handling")
    lines.append("")
    lines.append("- Duplicate `detection_id` groups were reinspected before clustering.")
    lines.append("- Identical-payload groups: one deterministic canonical observation per group (lowest `source_row_number`).")
    lines.append("- Conflicting-payload groups: flagged for investigation, not silently discarded.")
    lines.append("- Traceability mapping preserves all original `source_row_number` references.")
    if not duplicate_inspection.empty:
        lines.append("")
        lines.append(_df_to_markdown_table(duplicate_inspection.head(20)))
    lines.append("")
    lines.append("## Configuration Results (36 configs)")
    lines.append("")
    cols = [
        "config_id", "eps_km", "min_samples", "temporal_window_hours",
        "temporal_windows_with_observations", "temporal_windows_with_clusters",
        "total_clusters", "total_clustered_observations", "total_noise_observations",
        "pct_observations_clustered", "pct_observations_noise",
        "min_cluster_size", "median_cluster_size", "max_cluster_size",
    ]
    lines.append(_df_to_markdown_table(config_summary[cols]))
    lines.append("")
    lines.append("## Sensitivity Analysis")
    lines.append("")
    # Aggregates by eps
    by_eps = config_summary.groupby("eps_km", as_index=False).agg(
        mean_clusters=("total_clusters", "mean"),
        mean_noise_pct=("pct_observations_noise", "mean"),
        mean_clustered_pct=("pct_observations_clustered", "mean"),
    )
    lines.append("### By eps (km)")
    lines.append("")
    lines.append(_df_to_markdown_table(by_eps))
    lines.append("")
    by_ms = config_summary.groupby("min_samples", as_index=False).agg(
        mean_clusters=("total_clusters", "mean"),
        mean_noise_pct=("pct_observations_noise", "mean"),
        mean_clustered_pct=("pct_observations_clustered", "mean"),
    )
    lines.append("### By min_samples")
    lines.append("")
    lines.append(_df_to_markdown_table(by_ms))
    lines.append("")
    by_win = config_summary.groupby("temporal_window_hours", as_index=False).agg(
        mean_clusters=("total_clusters", "mean"),
        mean_noise_pct=("pct_observations_noise", "mean"),
        mean_clustered_pct=("pct_observations_clustered", "mean"),
    )
    lines.append("### By temporal window (hours)")
    lines.append("")
    lines.append(_df_to_markdown_table(by_win))
    lines.append("")

    # Stability observations
    lines.append("## Evidence-based observations")
    lines.append("")
    if not config_summary.empty:
        max_clusters = config_summary.loc[config_summary["total_clusters"].idxmax()]
        min_noise = config_summary.loc[config_summary["pct_observations_noise"].idxmin()]
        lines.append(f"- Highest cluster count: `{max_clusters['config_id']}` with {int(max_clusters['total_clusters'])} clusters.")
        lines.append(f"- Lowest noise percentage: `{min_noise['config_id']}` with {min_noise['pct_observations_noise']:.2f}% noise.")
        lines.append("- High cluster count or low noise does not by itself indicate a better operational configuration; it may indicate over-fragmentation or over-merging.")
    if not cluster_summary.empty:
        large = cluster_summary[cluster_summary["observation_count"] >= cluster_summary["observation_count"].quantile(0.99)]
        lines.append(f"- Largest clusters (99th percentile by observation count): {len(large)} clusters; max size {int(cluster_summary['observation_count'].max())}.")
        lines.append(f"- Clusters with outside-reference-bbox observations: {int((cluster_summary['outside_reference_bbox_count'] > 0).sum())}.")
        lines.append(f"- Clusters with investigation-required observations: {int((cluster_summary['investigation_required_count'] > 0).sum())}.")
    lines.append("")
    lines.append("## Limitations")
    lines.append("")
    lines.append("- Organizer data is simulated/demo; results are not operational wildfire confirmations.")
    lines.append("- Confidence is ordinal and not a calibrated probability.")
    lines.append("- Negative FRP sentinels (-999) and missing FRP are not imputed; FRP statistics use only legitimate positive FRP values.")
    lines.append("- Approximate Algeria reference bbox is a sanity check, not an official boundary; out-of-bbox observations are retained and flagged.")
    lines.append("- Fixed temporal windows can split detections near boundaries; no cross-window merging is performed.")
    lines.append("- DBSCAN labels are local to window/config; experiment-specific cluster IDs are provided for traceability.")
    lines.append("")
    lines.append("## Recommendations for next milestone")
    lines.append("")
    lines.append("- Review stable mid-range configurations (e.g., compare eps=5km/min_samples=3 across windows) against over-fragmented and over-merged extremes.")
    lines.append("- Before selecting parameters, inspect cluster spatial footprints and boundary-split cases.")
    lines.append("- Do not select a configuration solely by cluster count or noise percentage.")
    lines.append("- Carry investigation flags, duplicate traceability, and unknown FRP/confidence into Phase 3 temporal persistence analysis.")
    lines.append("")
    return "\n".join(lines)

def run_dbscan_sensitivity(
    *,
    normalized_path: Path | str,
    output_dir: Path | str,
    rejected_path: Path | str | None = None,
    metadata_path: Path | str | None = None,
    raw_path: Path | str | None = None,
    reference_bbox: tuple[float, float, float, float] | None = ALGERIA_REFERENCE_BBOX,
    eps_km_values: Iterable[float] = DEFAULT_EPS_KM,
    min_samples_values: Iterable[int] = DEFAULT_MIN_SAMPLES,
    temporal_window_hours_values: Iterable[int] = DEFAULT_TEMPORAL_WINDOWS_HOURS,
    earth_radius_km: float = EARTH_RADIUS_KM,
) -> dict[str, Any]:
    """Run Phase 2 DBSCAN sensitivity experiment and write outputs."""
    normalized_path = Path(normalized_path).resolve()
    output_dir = Path(output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    configs = build_experiment_configs(eps_km_values, min_samples_values, temporal_window_hours_values)
    LOGGER.info("Built %d configurations", len(configs))

    validator = OrganizerFirmsValidator(reference_bbox=reference_bbox)
    validation = validator.validate_paths(
        normalized_path=normalized_path,
        rejected_path=rejected_path,
        metadata_path=metadata_path,
        raw_path=raw_path,
    )
    validated_norm = validation.validated["normalized"]

    canonical_obs, traceability, duplicate_inspection = prepare_canonical_observations(
        validated_norm, reference_bbox=reference_bbox
    )

    assignments_path = output_dir / "dbscan_assignments.csv"
    exp = run_sensitivity_experiment(
        canonical_obs,
        configs=configs,
        earth_radius_km=earth_radius_km,
        assignments_path=assignments_path,
    )

    config_df = pd.DataFrame(exp["config_summaries"])
    cluster_df = pd.DataFrame(exp["cluster_summaries"])

    summary_path = output_dir / "dbscan_sensitivity_summary.csv"
    cluster_path = output_dir / "dbscan_cluster_summary.csv"
    metadata_out_path = output_dir / "dbscan_experiment_metadata.json"
    report_path = output_dir / "DBSCAN_SENSITIVITY_REPORT.md"
    trace_path = output_dir / "dbscan_canonical_traceability.csv"
    dup_path = output_dir / "dbscan_duplicate_inspection.csv"

    _write_csv_atomic(config_df, summary_path)
    _write_csv_atomic(cluster_df, cluster_path)
    _write_csv_atomic(traceability, trace_path)
    _write_csv_atomic(duplicate_inspection, dup_path)

    observation_counts = {
        "normalized_rows": len(validated_norm.frame),
        "canonical_observations": len(canonical_obs),
        "eligible_canonical_observations": sum(1 for o in canonical_obs if o.clustering_eligible),
        "excluded_canonical_observations": sum(1 for o in canonical_obs if not o.clustering_eligible),
        "investigation_required_canonical": sum(1 for o in canonical_obs if o.validation_status == STATUS_INVESTIGATION),
        "outside_reference_bbox_canonical": sum(1 for o in canonical_obs if o.outside_algeria_reference_bbox),
        "duplicate_groups": int(duplicate_inspection.shape[0]),
        "identical_duplicate_groups": int(duplicate_inspection["payload_identical"].astype(bool).sum()) if not duplicate_inspection.empty else 0,
        "conflicting_duplicate_groups": int((~duplicate_inspection["payload_identical"].astype(bool)).sum()) if not duplicate_inspection.empty else 0,
    }

    output_paths = {
        "summary_csv": str(summary_path),
        "cluster_summary_csv": str(cluster_path),
        "assignments_csv": str(assignments_path),
        "metadata_json": str(metadata_out_path),
        "report_md": str(report_path),
        "traceability_csv": str(trace_path),
        "duplicate_inspection_csv": str(dup_path),
    }

    metadata_payload = build_experiment_metadata(
        input_path=normalized_path,
        input_sha256=_sha256_file(normalized_path),
        configs=configs,
        earth_radius_km=earth_radius_km,
        reference_bbox=reference_bbox,
        duplicate_inspection=duplicate_inspection,
        traceability_path=trace_path,
        output_paths=output_paths,
        observation_counts=observation_counts,
    )
    _write_json_atomic(metadata_payload, metadata_out_path)

    report = build_sensitivity_report(
        metadata=metadata_payload,
        config_summary=config_df,
        cluster_summary=cluster_df,
        duplicate_inspection=duplicate_inspection,
        observation_counts=observation_counts,
    )
    report_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=report_path.parent, delete=False, suffix=".tmp"
    ) as tf:
        tmp = Path(tf.name)
        tf.write(report)
    os.replace(tmp, report_path)

    LOGGER.info("Wrote experiment outputs to %s", output_dir)
    return {
        "output_paths": output_paths,
        "observation_counts": observation_counts,
        "config_count": len(configs),
        "assignment_count": exp["assignment_count"],
        "validation_summary": validation.summary,
    }
