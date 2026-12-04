"""Phase 2.1 close-out: requested candidates and filtered-cohort diagnostics.

Writes only uniquely named files under QA_VISUALIZATIONS. It refuses to
overwrite any close-out deliverable and never writes to Phase 1/2 artifacts.
"""

from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import DBSCAN

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from intelligence.fire.organizer import ALGERIA_REFERENCE_BBOX, OrganizerFirmsValidator
from audit_dbscan_phase2 import EARTH_RADIUS_KM, haversine_array_km, make_svg_map, window_start


EXPERIMENT_DIR = HERE.parent
INPUT = ROOT / "data/02_PROCESSED_DATA/ORGANIZER/TRACK2_EARTHWATCH/firms_thermal_detections_normalized.csv"
SUMMARY = EXPERIMENT_DIR / "dbscan_sensitivity_summary.csv"
OLD_COMPARISON = HERE / "candidate_configuration_comparison.csv"
CONFIGURATIONS = [(e, m, w) for e in (2.0, 5.0, 10.0) for m in (2, 3, 5) for w in (1, 3, 6, 24)]
OLD_CANDIDATES = ["eps5km_ms3_win1h", "eps5km_ms3_win6h", "eps5km_ms3_win24h"]
REQUESTED_CANDIDATES = ["eps5km_ms3_win3h", "eps5km_ms3_win6h", "eps2km_ms3_win3h"]
ALL_CANDIDATES = OLD_CANDIDATES + [c for c in REQUESTED_CANDIDATES if c not in OLD_CANDIDATES]
OUTPUTS = [
    "candidate_configuration_comparison_6_candidates.csv",
    "candidate_configuration_comparison_6_candidates.svg",
    "candidate_cluster_footprints_requested.csv",
    "quality_stratified_diagnostics_108_runs.csv",
    "quality_stratified_candidate_diagnostics.csv",
    "phase2_closeout_results.json",
    "eps5km_ms3_win3h_geographical_footprint_requested.svg",
    "eps5km_ms3_win6h_geographical_footprint_requested.svg",
    "eps2km_ms3_win3h_geographical_footprint_requested.svg",
    "original_artifact_hashes_closeout.json",
]
SOURCE_ARTIFACTS = [
    INPUT,
    EXPERIMENT_DIR / "dbscan_assignments.csv",
    EXPERIMENT_DIR / "dbscan_sensitivity_summary.csv",
    EXPERIMENT_DIR / "dbscan_cluster_summary.csv",
    EXPERIMENT_DIR / "dbscan_canonical_traceability.csv",
    EXPERIMENT_DIR / "dbscan_duplicate_inspection.csv",
    EXPERIMENT_DIR / "dbscan_experiment_metadata.json",
    EXPERIMENT_DIR / "DBSCAN_SENSITIVITY_REPORT.md",
    HERE / "candidate_configuration_comparison.csv",
    HERE / "candidate_configuration_comparison.svg",
    HERE / "candidate_cluster_footprints.csv",
    HERE / "phase2_audit_results.json",
    HERE / "eps5km_ms3_win1h_geographical_footprint.svg",
    HERE / "eps5km_ms3_win6h_geographical_footprint.svg",
    HERE / "eps5km_ms3_win24h_geographical_footprint.svg",
    ROOT / "intelligence/fire/clustering.py",
    ROOT / "intelligence/fire/organizer.py",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def config_id(eps: float, min_samples: int, hours: int) -> str:
    return f"eps{int(eps)}km_ms{min_samples}_win{hours}h"


def comparison_svg(rows: pd.DataFrame, target: Path) -> None:
    width, height = 1350, 920
    left, bar_width = 370, 850
    metrics = [
        ("Total clusters", "total_clusters", "#146C94"),
        ("Noise observations", "total_noise_observations", "#9ca3af"),
        ("Largest cluster", "max_cluster_size", "#EF6F6C"),
    ]
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
             '<rect width="100%" height="100%" fill="#fbfcfe"/>',
             '<text x="40" y="42" font-family="Arial" font-size="24" font-weight="bold">Six candidate configurations</text>',
             '<text x="40" y="66" font-family="Arial" font-size="14" fill="#4b5563">The first three rows preserve the earlier comparison; the next three are the requested audit candidates.</text>']
    for chart_i, (title, column, color) in enumerate(metrics):
        y0 = 105 + chart_i * 265
        maximum = max(float(v) for v in rows[column]) or 1.0
        parts.append(f'<text x="40" y="{y0}" font-family="Arial" font-size="17" font-weight="bold">{title}</text>')
        for i, row in enumerate(rows.to_dict("records")):
            y = y0 + 24 + i * 30
            value = float(row[column])
            w = bar_width * value / maximum
            parts.append(f'<text x="40" y="{y+15}" font-family="Arial" font-size="12">{row["config_id"]}</text>')
            parts.append(f'<rect x="{left}" y="{y}" width="{w:.1f}" height="20" rx="3" fill="{color}"/>')
            parts.append(f'<text x="{left+w+8:.1f}" y="{y+15}" font-family="Arial" font-size="12">{value:,.0f}</text>')
    parts.append("</svg>")
    target.write_text("\n".join(parts), encoding="utf-8")


def run() -> dict[str, object]:
    collisions = [name for name in OUTPUTS if (HERE / name).exists()]
    if collisions:
        raise FileExistsError(f"Refusing to overwrite existing close-out artifacts: {collisions}")
    before = {str(path.relative_to(ROOT)): sha256(path) for path in SOURCE_ARTIFACTS}
    raw = pd.read_csv(INPUT, dtype=str, keep_default_na=False)
    validated = OrganizerFirmsValidator().validate_frame(raw, name="normalized", expected_is_valid=True)
    canonical = validated.frame.copy()
    canonical["source_row_number"] = pd.to_numeric(canonical.source_row_number, errors="raise").astype(int)
    canonical = canonical.sort_values("source_row_number").drop_duplicates("detection_id", keep="first").reset_index(drop=True)
    canonical["acq_datetime_utc"] = pd.to_datetime(canonical.acq_datetime_utc, utc=True, errors="raise")
    canonical["latitude"] = pd.to_numeric(canonical.latitude, errors="raise")
    canonical["longitude"] = pd.to_numeric(canonical.longitude, errors="raise")
    min_lon, min_lat, max_lon, max_lat = ALGERIA_REFERENCE_BBOX
    canonical["outside_reference_bbox"] = ~(
        canonical.longitude.between(min_lon, max_lon) & canonical.latitude.between(min_lat, max_lat)
    )
    if len(raw) != 15200 or len(canonical) != 15000:
        raise AssertionError(f"Input/canonical counts changed: raw={len(raw)}, canonical={len(canonical)}")
    outside_count = int(canonical.outside_reference_bbox.sum())
    investigation_count = int(canonical.validation_status.eq("investigation_required").sum())
    if (outside_count, investigation_count) != (984, 2616):
        raise AssertionError(f"Expected 984 outside-box and 2,616 investigation observations; got {(outside_count, investigation_count)}")

    cohorts = {
        "all_canonical": canonical,
        "exclude_outside_reference_bbox": canonical.loc[~canonical.outside_reference_bbox].copy(),
        "exclude_investigation_required": canonical.loc[canonical.validation_status.ne("investigation_required")].copy(),
    }
    full_summary = pd.read_csv(SUMMARY).set_index("config_id")
    diagnostic_rows: list[dict[str, object]] = []
    requested_frames: dict[str, pd.DataFrame] = {}
    requested_footprints: list[dict[str, object]] = []
    requested_comparisons: list[dict[str, object]] = []
    for eps, min_samples, hours in CONFIGURATIONS:
        cid = config_id(eps, min_samples, hours)
        for cohort_name, cohort in cohorts.items():
            work = cohort[["source_row_number", "latitude", "longitude", "acq_datetime_utc", "outside_reference_bbox", "validation_status"]].copy()
            starts = window_start(work.acq_datetime_utc, hours)
            ends = starts + pd.Timedelta(hours=hours)
            work["window_id"] = f"win{hours}h_" + starts.dt.strftime("%Y%m%dT%H%M%SZ") + "_" + ends.dt.strftime("%Y%m%dT%H%M%SZ")
            work["dbscan_label"] = -1
            cluster_sizes: list[int] = []
            for _, group in work.groupby("window_id", sort=True):
                labels = DBSCAN(eps=eps / EARTH_RADIUS_KM, min_samples=min_samples, metric="haversine", algorithm="ball_tree", n_jobs=1).fit_predict(np.radians(group[["latitude", "longitude"]].to_numpy(float)))
                work.loc[group.index, "dbscan_label"] = labels
                unique, counts = np.unique(labels[labels >= 0], return_counts=True)
                cluster_sizes.extend(int(n) for n in counts)
            noise_count = int((work.dbscan_label < 0).sum())
            cluster_count = len(cluster_sizes)
            clustered_count = len(work) - noise_count
            diagnostic_rows.append({
                "config_id": cid, "eps_km": eps, "min_samples": min_samples,
                "temporal_window_hours": hours, "cohort": cohort_name,
                "cohort_observations": len(work), "temporal_windows": work.window_id.nunique(),
                "total_clusters": cluster_count, "clustered_observations": clustered_count,
                "noise_observations": noise_count,
                "clustered_pct": 100 * clustered_count / len(work) if len(work) else 0,
                "noise_pct": 100 * noise_count / len(work) if len(work) else 0,
                "min_cluster_size": min(cluster_sizes) if cluster_sizes else 0,
                "median_cluster_size": float(np.median(cluster_sizes)) if cluster_sizes else 0,
                "max_cluster_size": max(cluster_sizes) if cluster_sizes else 0,
            })
            if cohort_name == "all_canonical":
                original = full_summary.loc[cid]
                expected = (int(original.total_clusters), int(original.total_clustered_observations), int(original.total_noise_observations))
                observed = (cluster_count, clustered_count, noise_count)
                if observed != expected:
                    raise AssertionError(f"Full-population closeout mismatch for {cid}: {observed} vs {expected}")
            if cid in REQUESTED_CANDIDATES and cohort_name == "all_canonical":
                requested_frames[cid] = work.copy()
                sizes_by_group = work[work.dbscan_label >= 0].groupby(["window_id", "dbscan_label"], sort=True)
                radii: list[float] = []
                widths: list[float] = []
                heights: list[float] = []
                for (window_id, label), cluster in sizes_by_group:
                    center_lat, center_lon = float(cluster.latitude.mean()), float(cluster.longitude.mean())
                    radius = float(haversine_array_km(cluster.latitude.to_numpy(float), cluster.longitude.to_numpy(float), center_lat, center_lon).max(initial=0.0))
                    width = float(haversine_array_km(np.array([center_lat]), np.array([float(cluster.longitude.max())]), center_lat, float(cluster.longitude.min()))[0])
                    height = float(haversine_array_km(np.array([float(cluster.latitude.max())]), np.array([center_lon]), float(cluster.latitude.min()), center_lon)[0])
                    radii.append(radius); widths.append(width); heights.append(height)
                    requested_footprints.append({
                        "config_id": cid, "window_id": window_id, "dbscan_label": int(label),
                        "observation_count": len(cluster), "centroid_latitude": center_lat,
                        "centroid_longitude": center_lon, "bbox_min_latitude": float(cluster.latitude.min()),
                        "bbox_min_longitude": float(cluster.longitude.min()), "bbox_max_latitude": float(cluster.latitude.max()),
                        "bbox_max_longitude": float(cluster.longitude.max()), "max_distance_from_centroid_km": radius,
                        "approx_bbox_width_km": width, "approx_bbox_height_km": height,
                        "outside_reference_bbox_count": int(cluster.outside_reference_bbox.sum()),
                    })
                requested_comparisons.append({
                    "config_id": cid, "eps_km": eps, "min_samples": min_samples,
                    "temporal_window_hours": hours, "total_clusters": cluster_count,
                    "total_clustered_observations": clustered_count, "total_noise_observations": noise_count,
                    "noise_pct": 100 * noise_count / len(work), "max_cluster_size": max(cluster_sizes, default=0),
                    "p95_cluster_centroid_radius_km": float(np.percentile(radii, 95)) if radii else 0,
                    "max_cluster_centroid_radius_km": max(radii, default=0),
                    "max_approx_bbox_width_km": max(widths, default=0),
                    "max_approx_bbox_height_km": max(heights, default=0),
                    "clusters_with_outside_bbox_observations": sum(int(row["config_id"] == cid and row["outside_reference_bbox_count"] > 0) for row in requested_footprints),
                })

    diagnostic_frame = pd.DataFrame(diagnostic_rows)
    requested_frame = pd.DataFrame(requested_comparisons)
    original_candidates = pd.read_csv(OLD_COMPARISON)
    # Keep all previous candidate rows byte-for-byte in their existing file;
    # this new table is a combined, separately named close-out comparison.
    original_labeled = original_candidates.copy()
    original_labeled.insert(0, "candidate_set", "Initial audit (1h/6h/24h)")
    requested_labeled = requested_frame.copy()
    requested_labeled.insert(0, "candidate_set", "Requested close-out (A/B/C)")
    combined = pd.concat([original_labeled, requested_labeled], ignore_index=True)
    diagnostic_candidates = diagnostic_frame.loc[diagnostic_frame.config_id.isin(ALL_CANDIDATES)].copy()
    old_diag = diagnostic_candidates.loc[diagnostic_candidates.config_id.isin(OLD_CANDIDATES)].copy()
    old_diag.insert(0, "candidate_set", "Initial audit (1h/6h/24h)")
    requested_diag = diagnostic_candidates.loc[diagnostic_candidates.config_id.isin(REQUESTED_CANDIDATES)].copy()
    requested_diag.insert(0, "candidate_set", "Requested close-out (A/B/C)")
    candidate_diagnostics = pd.concat([old_diag, requested_diag], ignore_index=True)
    after = {str(path.relative_to(ROOT)): sha256(path) for path in SOURCE_ARTIFACTS}
    if before != after:
        changed = [key for key in before if before[key] != after.get(key)]
        raise AssertionError(f"Original artifacts changed during close-out: {changed}")

    diagnostic_frame.to_csv(HERE / OUTPUTS[3], index=False)
    candidate_diagnostics.to_csv(HERE / OUTPUTS[4], index=False)
    combined.to_csv(HERE / OUTPUTS[0], index=False)
    pd.DataFrame(requested_footprints).to_csv(HERE / OUTPUTS[2], index=False)
    comparison_svg(combined, HERE / OUTPUTS[1])
    for cid, frame in requested_frames.items():
        frame["outside_algeria_reference_bbox"] = frame.outside_reference_bbox
        make_svg_map(frame, cid, HERE / f"{cid}_geographical_footprint_requested.svg")

    result = {
        "normalized_sha256": before[str(INPUT.relative_to(ROOT))],
        "source_artifacts_unchanged_during_closeout": before == after,
        "source_artifact_hashes": before,
        "canonical_population": len(canonical),
        "outside_reference_bbox_count": outside_count,
        "outside_reference_bbox_exclusion_population": len(cohorts["exclude_outside_reference_bbox"]),
        "investigation_required_count": investigation_count,
        "non_investigation_exclusion_population": len(cohorts["exclude_investigation_required"]),
        "diagnostic_configurations": len(CONFIGURATIONS),
        "diagnostic_cohorts": list(cohorts),
        "diagnostic_rows": len(diagnostic_frame),
        "full_population_matches_original_summary": True,
        "requested_candidates": requested_comparisons,
        "output_files": OUTPUTS,
    }
    (HERE / OUTPUTS[5]).write_text(json.dumps(result, indent=2), encoding="utf-8")
    (HERE / OUTPUTS[9]).write_text(json.dumps({"sha256": before, "unchanged_during_closeout": before == after}, indent=2), encoding="utf-8")
    return result


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
