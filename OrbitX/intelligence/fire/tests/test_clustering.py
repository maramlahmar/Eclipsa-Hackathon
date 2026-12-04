"""Tests for P01 FireFingerprint DBSCAN sensitivity experiment (Phase 2)."""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from intelligence.fire.clustering import (
    EARTH_RADIUS_KM,
    EXCLUSION_INVALID_COORDINATES,
    EXCLUSION_INVALID_TIMESTAMP,
    build_experiment_configs,
    haversine_km,
    inspect_duplicate_groups,
    km_to_radians,
    prepare_canonical_observations,
    run_dbscan_window,
    run_sensitivity_experiment,
    temporal_window_bounds,
)
from intelligence.fire.organizer import (
    ORGANIZER_COLUMNS,
    STATUS_INVESTIGATION,
    STATUS_VALID,
    OrganizerFirmsValidator,
)


def _row(**overrides: str) -> dict[str, str]:
    base = {c: "" for c in ORGANIZER_COLUMNS}
    base.update(
        {
            "detection_id": "FIRMS-TEST-0001",
            "acq_datetime_utc": "2026-11-27T00:30:00Z",
            "acq_time_raw": "2026-11-27 00:30:00",
            "latitude": "36.75",
            "longitude": "3.06",
            "frp_mw": "25.0",
            "confidence_raw": "80",
            "confidence_class": "high",
            "confidence_score": "80",
            "satellite": "VIIRS_SNPP",
            "daynight": "D",
            "source_file": "firms_thermal_detections_15000.csv",
            "source_row_number": "2",
            "is_valid": "True",
            "quality_flags": "[]",
        }
    )
    base.update({k: str(v) for k, v in overrides.items()})
    return base


def _validated_frame(rows: list[dict[str, str]]):
    df = pd.DataFrame(rows)
    validator = OrganizerFirmsValidator()
    return validator.validate_frame(df, name="normalized", expected_is_valid=True)


def test_km_to_radians_uses_earth_radius():
    assert km_to_radians(6371.0088, 6371.0088) == pytest.approx(1.0)
    assert km_to_radians(10.0, 6371.0088) == pytest.approx(10.0 / 6371.0088)


def test_haversine_known_distance_and_coord_order():
    # Same point
    assert haversine_km(36.75, 3.06, 36.75, 3.06) == pytest.approx(0.0, abs=1e-9)
    # ~1 degree latitude ~111.19 km (approx)
    d = haversine_km(0.0, 0.0, 1.0, 0.0, earth_radius_km=EARTH_RADIUS_KM)
    assert 110.0 < d < 112.5
    # Coordinate order matters: [lat, lon] not [lon, lat]
    d1 = haversine_km(36.75, 3.06, 36.76, 3.06)
    d2 = haversine_km(3.06, 36.75, 3.06, 36.76)
    assert d1 != pytest.approx(d2)


def test_degree_to_radian_conversion_for_dbscan():
    coords_deg = np.array([[36.75, 3.06], [36.76, 3.07]], dtype=float)
    coords_rad = np.radians(coords_deg)
    assert coords_rad.shape == (2, 2)
    assert coords_rad[0, 0] == pytest.approx(math.radians(36.75))
    assert coords_rad[0, 1] == pytest.approx(math.radians(3.06))


def test_two_nearby_observations_cluster_and_distant_separate():
    rows = [
        _row(detection_id="A", source_row_number="2", latitude="36.75", longitude="3.06"),
        _row(detection_id="B", source_row_number="3", latitude="36.751", longitude="3.061"),
        _row(detection_id="C", source_row_number="4", latitude="37.50", longitude="4.50"),
    ]
    validated = _validated_frame(rows)
    canonical, _, _ = prepare_canonical_observations(validated)
    eligible = [o for o in canonical if o.clustering_eligible]
    labels = run_dbscan_window(eligible, eps_km=2.0, min_samples=2, earth_radius_km=EARTH_RADIUS_KM)
    by_id = {o.detection_id: int(l) for o, l in zip(eligible, labels.tolist())}
    assert by_id["A"] == by_id["B"]
    assert by_id["A"] >= 0
    assert by_id["C"] == -1


def test_min_samples_behavior():
    rows = [
        _row(detection_id="A", source_row_number="2", latitude="36.75", longitude="3.06"),
        _row(detection_id="B", source_row_number="3", latitude="36.751", longitude="3.061"),
    ]
    validated = _validated_frame(rows)
    canonical, _, _ = prepare_canonical_observations(validated)
    eligible = [o for o in canonical if o.clustering_eligible]
    labels_ms2 = run_dbscan_window(eligible, eps_km=2.0, min_samples=2)
    labels_ms3 = run_dbscan_window(eligible, eps_km=2.0, min_samples=3)
    assert set(labels_ms2.tolist()) != {-1}
    assert set(labels_ms3.tolist()) == {-1}


def test_fixed_utc_temporal_windows_and_boundaries():
    start, end, wid = temporal_window_bounds(pd.Timestamp("2026-11-27T00:59:59Z"), 1)
    assert start == pd.Timestamp("2026-11-27T00:00:00Z")
    assert end == pd.Timestamp("2026-11-27T01:00:00Z")
    start2, end2, _ = temporal_window_bounds(pd.Timestamp("2026-11-27T01:00:00Z"), 1)
    assert start2 == pd.Timestamp("2026-11-27T01:00:00Z")
    assert end2 == pd.Timestamp("2026-11-27T02:00:00Z")
    s24, e24, _ = temporal_window_bounds(pd.Timestamp("2026-11-27T23:59:59Z"), 24)
    assert s24 == pd.Timestamp("2026-11-27T00:00:00Z")
    assert e24 == pd.Timestamp("2026-11-28T00:00:00Z")


def test_duplicate_canonicalization_identical_payload():
    rows = [
        _row(detection_id="DUP", source_row_number="10", latitude="36.75", longitude="3.06"),
        _row(detection_id="DUP", source_row_number="2", latitude="36.75", longitude="3.06"),
    ]
    validated = _validated_frame(rows)
    canonical, trace, insp = prepare_canonical_observations(validated)
    assert len(canonical) == 1
    assert canonical[0].source_row_number == 2
    assert set(trace["source_row_number"].tolist()) == {2, 10}
    assert trace.loc[trace["source_row_number"] == 2, "is_canonical"].iloc[0] == True
    assert trace.loc[trace["source_row_number"] == 10, "is_canonical"].iloc[0] == False
    assert bool(insp.loc[insp["detection_id"] == "DUP", "payload_identical"].iloc[0]) is True


def test_conflicting_duplicate_payload_flagged_not_discarded():
    rows = [
        _row(detection_id="DUP", source_row_number="2", latitude="36.75", longitude="3.06", frp_mw="10"),
        _row(detection_id="DUP", source_row_number="3", latitude="36.75", longitude="3.06", frp_mw="20"),
    ]
    validated = _validated_frame(rows)
    canonical, trace, insp = prepare_canonical_observations(validated)
    assert len(canonical) == 2  # not silently discarded
    assert bool(insp.loc[insp["detection_id"] == "DUP", "payload_identical"].iloc[0]) is False
    assert all(o.duplicate_payload_conflict for o in canonical)
    assert all(o.validation_status == STATUS_INVESTIGATION for o in canonical)

def test_investigation_required_retained_when_spatially_eligible():
    rows = [
        _row(
            detection_id="INV",
            source_row_number="2",
            confidence_raw="",
            confidence_class="unknown",
            confidence_score="",
            quality_flags='["confidence_missing"]',
        )
    ]
    validated = _validated_frame(rows)
    assert validated.frame.loc[0, "validation_status"] == STATUS_INVESTIGATION
    canonical, _, _ = prepare_canonical_observations(validated)
    assert len(canonical) == 1
    assert canonical[0].clustering_eligible is True
    assert canonical[0].validation_status == STATUS_INVESTIGATION


def test_outside_reference_bbox_not_silently_discarded():
    rows = [
        _row(detection_id="OUT", source_row_number="2", latitude="45.0", longitude="3.0")
    ]
    validated = _validated_frame(rows)
    canonical, _, _ = prepare_canonical_observations(validated)
    assert len(canonical) == 1
    assert canonical[0].outside_algeria_reference_bbox is True
    assert canonical[0].clustering_eligible is True


def test_missing_frp_and_confidence_handling():
    rows = [
        _row(
            detection_id="MISS",
            source_row_number="2",
            frp_mw="",
            confidence_raw="",
            confidence_class="unknown",
            confidence_score="",
            quality_flags='["confidence_missing"]',
        )
    ]
    validated = _validated_frame(rows)
    canonical, _, _ = prepare_canonical_observations(validated)
    obs = canonical[0]
    assert obs.frp_mw is None
    assert obs.confidence_raw == ""
    assert obs.clustering_eligible is True


def test_noise_observations_remain_in_output(tmp_path: Path):
    rows = [
        _row(detection_id="A", source_row_number="2", latitude="36.75", longitude="3.06"),
        _row(detection_id="B", source_row_number="3", latitude="37.90", longitude="5.50"),
    ]
    validated = _validated_frame(rows)
    canonical, _, _ = prepare_canonical_observations(validated)
    configs = build_experiment_configs(eps_km_values=[2.0], min_samples_values=[2], temporal_window_hours_values=[24])
    out = tmp_path / "assignments.csv"
    res = run_sensitivity_experiment(canonical, configs=configs, assignments_path=out)
    df = pd.read_csv(out)
    assert len(df) == 2
    assert set(df["is_noise"].astype(str).str.lower()) == {"true"}
    assert res["config_summaries"][0]["total_noise_observations"] == 2


def test_traceability_of_original_source_rows():
    rows = [
        _row(detection_id="DUP", source_row_number="10"),
        _row(detection_id="DUP", source_row_number="2"),
        _row(detection_id="UNIQ", source_row_number="5"),
    ]
    validated = _validated_frame(rows)
    canonical, trace, _ = prepare_canonical_observations(validated)
    assert set(trace["source_row_number"].astype(int).tolist()) == {2, 5, 10}
    dup_trace = trace[trace["detection_id"] == "DUP"]
    assert dup_trace["canonical_source_row_number"].astype(int).nunique() == 1
    assert int(dup_trace["canonical_source_row_number"].iloc[0]) == 2


def test_empty_input_experiment():
    configs = build_experiment_configs(eps_km_values=[2.0], min_samples_values=[2], temporal_window_hours_values=[24])
    res = run_sensitivity_experiment([], configs=configs)
    assert res["assignment_count"] == 0
    assert res["config_summaries"][0]["total_canonical_observations"] == 0


def test_reproducibility(tmp_path: Path):
    rows = [
        _row(detection_id="A", source_row_number="2", latitude="36.75", longitude="3.06"),
        _row(detection_id="B", source_row_number="3", latitude="36.751", longitude="3.061"),
        _row(detection_id="C", source_row_number="4", latitude="37.50", longitude="4.50"),
    ]
    validated = _validated_frame(rows)
    canonical, _, _ = prepare_canonical_observations(validated)
    configs = build_experiment_configs(eps_km_values=[5.0], min_samples_values=[2], temporal_window_hours_values=[24])
    p1 = tmp_path / "a.csv"
    p2 = tmp_path / "b.csv"
    r1 = run_sensitivity_experiment(canonical, configs=configs, assignments_path=p1)
    r2 = run_sensitivity_experiment(canonical, configs=configs, assignments_path=p2)
    assert p1.read_bytes() == p2.read_bytes()
    assert r1["config_summaries"] == r2["config_summaries"]

def test_invalid_coordinates_excluded_with_reason(tmp_path: Path):
    rows = [
        _row(detection_id="BAD", source_row_number="2", latitude="999.0", longitude="3.06"),
        _row(detection_id="GOOD", source_row_number="3", latitude="36.75", longitude="3.06"),
    ]
    validated = _validated_frame(rows)
    canonical, _, _ = prepare_canonical_observations(validated)
    bad = [o for o in canonical if o.detection_id == "BAD"][0]
    assert bad.clustering_eligible is False
    assert bad.exclusion_reason == EXCLUSION_INVALID_COORDINATES
    configs = build_experiment_configs(eps_km_values=[2.0], min_samples_values=[2], temporal_window_hours_values=[24])
    out = tmp_path / "assignments.csv"
    run_sensitivity_experiment(canonical, configs=configs, assignments_path=out)
    df = pd.read_csv(out)
    bad_row = df[df["detection_id"] == "BAD"].iloc[0]
    assert str(bad_row["is_excluded"]).lower() == "true"
    assert bad_row["exclusion_reason"] == EXCLUSION_INVALID_COORDINATES


def test_invalid_timestamp_excluded_with_reason():
    rows = [
        _row(detection_id="BADTS", source_row_number="2", acq_datetime_utc="not-a-timestamp"),
    ]
    validated = _validated_frame(rows)
    canonical, _, _ = prepare_canonical_observations(validated)
    bad = canonical[0]
    assert bad.clustering_eligible is False
    assert bad.exclusion_reason == EXCLUSION_INVALID_TIMESTAMP


def test_experiment_config_count_is_36():
    configs = build_experiment_configs()
    assert len(configs) == 36

def test_frp_stats_use_only_positive_legitimate_values(tmp_path: Path):
    rows = [
        _row(detection_id="A", source_row_number="2", latitude="36.75", longitude="3.06", frp_mw="10.0"),
        _row(detection_id="B", source_row_number="3", latitude="36.751", longitude="3.061", frp_mw="-999", quality_flags='["negative_frp"]'),
        _row(detection_id="C", source_row_number="4", latitude="36.752", longitude="3.062", frp_mw=""),
    ]
    validated = _validated_frame(rows)
    canonical, _, _ = prepare_canonical_observations(validated)
    configs = build_experiment_configs(eps_km_values=[2.0], min_samples_values=[2], temporal_window_hours_values=[24])
    out = tmp_path / "assignments.csv"
    res = run_sensitivity_experiment(canonical, configs=configs, assignments_path=out)
    clusters = pd.DataFrame(res["cluster_summaries"])
    assert len(clusters) == 1
    c = clusters.iloc[0]
    assert int(c["positive_frp_count"]) == 1
    assert float(c["positive_frp_min"]) == 10.0
    assert int(c["negative_frp_sentinel_count"]) == 1
    assert int(c["missing_frp_count"]) == 1
