"""Independent Phase 2.1 audit of the P01 DBSCAN sensitivity experiment.

Reads the normalized input and existing Phase 2 outputs. All artifacts created
by this script stay in this QA_VISUALIZATIONS directory. The implementation
under audit and its existing outputs are never written.
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import DBSCAN


HERE = Path(__file__).resolve().parent
EXPERIMENT_DIR = HERE.parent
REPO_ROOT = HERE.parents[5]
INPUT = REPO_ROOT / "data/02_PROCESSED_DATA/ORGANIZER/TRACK2_EARTHWATCH/firms_thermal_detections_normalized.csv"
ASSIGNMENTS = EXPERIMENT_DIR / "dbscan_assignments.csv"
SUMMARY = EXPERIMENT_DIR / "dbscan_sensitivity_summary.csv"
CLUSTERS = EXPERIMENT_DIR / "dbscan_cluster_summary.csv"
TRACE = EXPERIMENT_DIR / "dbscan_canonical_traceability.csv"
DUPLICATES = EXPERIMENT_DIR / "dbscan_duplicate_inspection.csv"
METADATA = EXPERIMENT_DIR / "dbscan_experiment_metadata.json"
EXPECTED_SHA256 = "5ba0a1168c4ed0f12d414749992e48d99d2529e1c99686be69dae6c3a24ded0d"
EARTH_RADIUS_KM = 6371.0088
CONFIGS = [(5.0, 3, 1), (5.0, 3, 6), (5.0, 3, 24)]
BBOX = (-8.75, 18.9, 12.05, 37.15)  # min lon, min lat, max lon, max lat
PALETTE = ["#146C94", "#19A7CE", "#F6C90E", "#EF6F6C", "#7A5195", "#2A9D8F", "#F9844A", "#577590", "#90BE6D", "#E76F51", "#43AA8B", "#F94144"]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def labels_partition(frame: pd.DataFrame, label_col: str) -> tuple[set[tuple[str, tuple[int, ...]]], set[tuple[str, int]]]:
    clusters: set[tuple[str, tuple[int, ...]]] = set()
    noise: set[tuple[str, int]] = set()
    for window, group in frame.groupby("window_id", sort=False):
        labels = pd.to_numeric(group[label_col], errors="coerce").fillna(-1).astype(int)
        for label in sorted(set(labels)):
            members = tuple(sorted(group.loc[labels == label, "source_row_number"].astype(int)))
            if label < 0:
                noise.update((str(window), row) for row in members)
            else:
                clusters.add((str(window), members))
    return clusters, noise


def window_start(ts: pd.Series, hours: int) -> pd.Series:
    midnight = ts.dt.normalize()
    elapsed_seconds = (ts - midnight).dt.total_seconds()
    bucket_seconds = hours * 3600
    return midnight + pd.to_timedelta(np.floor(elapsed_seconds / bucket_seconds) * bucket_seconds, unit="s")


def haversine_array_km(lat: np.ndarray, lon: np.ndarray, center_lat: float, center_lon: float) -> np.ndarray:
    lat1, lon1 = np.radians(lat), np.radians(lon)
    lat2, lon2 = math.radians(center_lat), math.radians(center_lon)
    dlat, dlon = lat1 - lat2, lon1 - lon2
    a = np.sin(dlat / 2) ** 2 + np.cos(lat1) * math.cos(lat2) * np.sin(dlon / 2) ** 2
    return EARTH_RADIUS_KM * 2 * np.arcsin(np.sqrt(np.clip(a, 0, 1)))


def make_svg_map(frame: pd.DataFrame, config_id: str, target: Path) -> None:
    width, height = 1200, 800
    left, top, plot_w, plot_h = 100, 70, 1020, 630
    lon_min, lon_max = float(frame.longitude.min()), float(frame.longitude.max())
    lat_min, lat_max = float(frame.latitude.min()), float(frame.latitude.max())
    xpad, ypad = max((lon_max - lon_min) * .04, .1), max((lat_max - lat_min) * .04, .1)
    lon_min, lon_max = lon_min - xpad, lon_max + xpad
    lat_min, lat_max = lat_min - ypad, lat_max + ypad

    def xy(lon: float, lat: float) -> tuple[float, float]:
        return left + (lon - lon_min) / (lon_max - lon_min) * plot_w, top + plot_h - (lat - lat_min) / (lat_max - lat_min) * plot_h

    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
             '<rect width="100%" height="100%" fill="#fbfcfe"/>',
             f'<text x="{left}" y="34" font-family="Arial" font-size="22" font-weight="bold">{config_id} — independent Haversine DBSCAN footprint</text>',
             f'<text x="{left}" y="56" font-family="Arial" font-size="13" fill="#4b5563">15,000 canonical detections; cluster colors are local to UTC window; gray = noise; orange outline = outside approximate reference box</text>']
    for lon in np.linspace(lon_min, lon_max, 7):
        x, _ = xy(float(lon), lat_min)
        parts.append(f'<line x1="{x:.1f}" y1="{top}" x2="{x:.1f}" y2="{top+plot_h}" stroke="#e5e7eb"/>')
        parts.append(f'<text x="{x:.1f}" y="{top+plot_h+24}" text-anchor="middle" font-family="Arial" font-size="12">{lon:.1f}°</text>')
    for lat in np.linspace(lat_min, lat_max, 6):
        _, y = xy(lon_min, float(lat))
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{left+plot_w}" y2="{y:.1f}" stroke="#e5e7eb"/>')
        parts.append(f'<text x="{left-12}" y="{y+4:.1f}" text-anchor="end" font-family="Arial" font-size="12">{lat:.1f}°</text>')
    # Draw the approximate reference box only where it intersects the map extent.
    bx1, by1 = xy(BBOX[0], BBOX[1]); bx2, by2 = xy(BBOX[2], BBOX[3])
    parts.append(f'<rect x="{bx1:.1f}" y="{by2:.1f}" width="{bx2-bx1:.1f}" height="{by1-by2:.1f}" fill="none" stroke="#f97316" stroke-width="2" stroke-dasharray="7 5"/>')
    for row in frame.itertuples(index=False):
        x, y = xy(float(row.longitude), float(row.latitude))
        noise = int(row.dbscan_label) < 0
        color = "#9ca3af" if noise else PALETTE[int(row.dbscan_label) % len(PALETTE)]
        outside = bool(row.outside_algeria_reference_bbox)
        stroke = "#c2410c" if outside else "#ffffff"
        sw = 1.0 if outside else .25
        parts.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="2.25" fill="{color}" fill-opacity=".68" stroke="{stroke}" stroke-width="{sw}"/>')
    parts += [f'<text x="{left+plot_w/2}" y="{height-22}" text-anchor="middle" font-family="Arial" font-size="14">Longitude</text>',
              f'<text x="22" y="{top+plot_h/2}" transform="rotate(-90 22 {top+plot_h/2})" text-anchor="middle" font-family="Arial" font-size="14">Latitude</text>',
              '</svg>']
    target.write_text("\n".join(parts), encoding="utf-8")


def make_comparison_svg(candidate_rows: list[dict[str, object]], target: Path) -> None:
    width, height = 1050, 560
    left, chart_w = 250, 710
    charts = [("Total clusters", "total_clusters", "#146C94"), ("Noise observations", "total_noise_observations", "#9ca3af"), ("Largest cluster", "max_cluster_size", "#EF6F6C")]
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
             '<rect width="100%" height="100%" fill="#fbfcfe"/>',
             '<text x="40" y="38" font-family="Arial" font-size="22" font-weight="bold">Candidate configuration comparison</text>']
    for chart_i, (title, key, color) in enumerate(charts):
        y0 = 85 + chart_i * 150
        max_v = max(float(row[key]) for row in candidate_rows) or 1
        parts.append(f'<text x="40" y="{y0}" font-family="Arial" font-size="16" font-weight="bold">{title}</text>')
        for i, row in enumerate(candidate_rows):
            y = y0 + 25 + i * 31
            value = float(row[key])
            bw = chart_w * value / max_v
            parts.append(f'<text x="40" y="{y+15}" font-family="Arial" font-size="13">{row["config_id"]}</text>')
            parts.append(f'<rect x="{left}" y="{y}" width="{bw:.1f}" height="20" rx="3" fill="{color}"/>')
            parts.append(f'<text x="{left+bw+8:.1f}" y="{y+15}" font-family="Arial" font-size="13">{value:,.0f}</text>')
    parts.append('</svg>')
    target.write_text("\n".join(parts), encoding="utf-8")


def run_audit() -> dict[str, object]:
    if not HERE.is_dir():
        raise RuntimeError("QA output directory must exist before audit files are written")
    source_sha = sha256(INPUT)
    source = pd.read_csv(INPUT, dtype=str, keep_default_na=False)
    if len(source) != 15200:
        raise AssertionError(f"Expected 15,200 normalized rows; observed {len(source)}")
    source["source_row_number"] = pd.to_numeric(source["source_row_number"], errors="raise").astype(int)
    source = source.sort_values("source_row_number").reset_index(drop=True)
    time = pd.to_datetime(source["acq_datetime_utc"], utc=True, errors="coerce")
    lat = pd.to_numeric(source["latitude"], errors="coerce")
    lon = pd.to_numeric(source["longitude"], errors="coerce")
    if time.isna().any() or lat.isna().any() or lon.isna().any():
        raise AssertionError("Normalized input contains missing/unparseable timestamp or coordinates")
    if not lat.between(-90, 90).all() or not lon.between(-180, 180).all():
        raise AssertionError("Normalized input contains out-of-range coordinates")
    source["latitude"] = lat
    source["longitude"] = lon
    source["acq_datetime_utc"] = time

    duplicate_sizes = source.groupby("detection_id").size()
    duplicate_ids = duplicate_sizes[duplicate_sizes > 1].index
    payload_cols = [c for c in source.columns if c != "source_row_number"]
    conflicting_duplicate_ids = []
    for detection_id in duplicate_ids:
        if len(source.loc[source.detection_id == detection_id, payload_cols].drop_duplicates()) != 1:
            conflicting_duplicate_ids.append(str(detection_id))
    canonical = source.drop_duplicates("detection_id", keep="first").copy()
    if len(canonical) != 15000 or conflicting_duplicate_ids:
        raise AssertionError(f"Canonicalization mismatch: {len(canonical)} canonical rows; conflicts={len(conflicting_duplicate_ids)}")
    canonical["outside_algeria_reference_bbox"] = ~(
        canonical.longitude.between(BBOX[0], BBOX[2]) & canonical.latitude.between(BBOX[1], BBOX[3])
    )

    metadata = json.loads(METADATA.read_text(encoding="utf-8"))
    expected_ids = metadata["parameters"]["config_ids"]
    if len(expected_ids) != 36 or len(set(expected_ids)) != 36:
        raise AssertionError("Metadata does not define exactly 36 unique configuration IDs")
    summary = pd.read_csv(SUMMARY)
    if set(summary.config_id) != set(expected_ids) or len(summary) != 36:
        raise AssertionError("Summary table does not cover metadata's 36 configurations exactly once")
    assignments = pd.read_csv(ASSIGNMENTS, usecols=["config_id", "source_row_number", "window_id", "dbscan_label", "cluster_id", "is_noise", "is_excluded", "validation_status", "outside_algeria_reference_bbox"])
    assignments["source_row_number"] = pd.to_numeric(assignments.source_row_number, errors="raise").astype(int)
    assignments["dbscan_label"] = pd.to_numeric(assignments.dbscan_label, errors="raise").astype(int)
    assignments["is_noise"] = assignments.is_noise.astype(str).str.lower().eq("true")
    assignments["is_excluded"] = assignments.is_excluded.astype(str).str.lower().eq("true")
    assignments["outside_algeria_reference_bbox"] = assignments.outside_algeria_reference_bbox.astype(str).str.lower().eq("true")
    if len(assignments) != 15000 * 36:
        raise AssertionError(f"Expected 540,000 assignment rows; got {len(assignments)}")
    if assignments.duplicated(["config_id", "source_row_number"]).any():
        raise AssertionError("Duplicate source-row assignment within a configuration")
    canonical_rows = set(canonical.source_row_number)
    if set(assignments.source_row_number) != canonical_rows:
        raise AssertionError("Assignment source-row set does not equal canonical source rows")
    if assignments.is_excluded.any():
        raise AssertionError("Unexpected excluded canonical observations in assignment output")
    if not assignments.is_noise.equals(assignments.dbscan_label.eq(-1)):
        raise AssertionError("is_noise flags disagree with DBSCAN label -1")
    outside_by_row = canonical.set_index("source_row_number").outside_algeria_reference_bbox.astype(bool)
    if int(outside_by_row.sum()) != 984:
        raise AssertionError(f"Expected 984 outside-reference-box canonical observations; found {int(outside_by_row.sum())}")
    assignment_outside = assignments.source_row_number.map(outside_by_row)
    if not assignments.outside_algeria_reference_bbox.equals(assignment_outside.astype(bool)):
        raise AssertionError("Assignment outside-reference-box flags disagree with coordinates")
    if (assignments.validation_status == "investigation_required").sum() != 2616 * 36:
        raise AssertionError("Investigation-required assignment counts disagree with Phase 2 metadata")

    reference_summary = []
    candidate_frames: dict[str, pd.DataFrame] = {}
    source_for_cluster = canonical.set_index("source_row_number")
    canonical_ts = canonical["acq_datetime_utc"]
    for eps_km in (2.0, 5.0, 10.0):
        for min_samples in (2, 3, 5):
            for hours in (1, 3, 6, 24):
                config_id = f"eps{int(eps_km)}km_ms{min_samples}_win{hours}h"
                source_column = window_start(canonical_ts, hours)
                window_ends = source_column + pd.Timedelta(hours=hours)
                window_ids = (
                    f"win{hours}h_"
                    + source_column.dt.strftime("%Y%m%dT%H%M%SZ")
                    + "_"
                    + window_ends.dt.strftime("%Y%m%dT%H%M%SZ")
                )
                win_data = canonical[["source_row_number", "latitude", "longitude", "outside_algeria_reference_bbox"]].copy()
                win_data["window_start"] = source_column
                win_data["window_id"] = window_ids
                win_data["dbscan_label"] = -1
                for _, group in win_data.groupby("window_id", sort=True):
                    coords_rad = np.radians(group[["latitude", "longitude"]].to_numpy(float))
                    model = DBSCAN(eps=eps_km / EARTH_RADIUS_KM, min_samples=min_samples, metric="haversine", algorithm="ball_tree", n_jobs=1)
                    win_data.loc[group.index, "dbscan_label"] = model.fit_predict(coords_rad)
                actual = assignments.loc[assignments.config_id == config_id]
                ref_clusters, ref_noise = labels_partition(win_data, "dbscan_label")
                actual_clusters, actual_noise = labels_partition(actual, "dbscan_label")
                if ref_clusters != actual_clusters or ref_noise != actual_noise:
                    missing = len(ref_clusters - actual_clusters)
                    extra = len(actual_clusters - ref_clusters)
                    raise AssertionError(f"Independent DBSCAN partition mismatch for {config_id}: missing={missing}, extra={extra}, noise_ref={len(ref_noise)}, noise_output={len(actual_noise)}")
                sizes = [len(members) for _, members in ref_clusters]
                noise_count = len(ref_noise)
                row = summary.loc[summary.config_id == config_id].iloc[0]
                expected_values = {
                    "total_clusters": len(ref_clusters),
                    "total_clustered_observations": 15000 - noise_count,
                    "total_noise_observations": noise_count,
                    "total_canonical_observations": 15000,
                    "eligible_observations": 15000,
                    "temporal_windows_with_observations": win_data.window_id.nunique(),
                    "temporal_windows_with_clusters": len(set(window for window, _ in ref_clusters)),
                    "min_cluster_size": min(sizes) if sizes else 0,
                    "median_cluster_size": float(np.median(sizes)) if sizes else 0.0,
                    "max_cluster_size": max(sizes) if sizes else 0,
                    "outside_reference_bbox_observations": 984,
                    "investigation_required_observations": 2616,
                }
                for key, expected in expected_values.items():
                    if not math.isclose(float(row[key]), float(expected), abs_tol=1e-9):
                        raise AssertionError(f"{config_id}: summary {key}={row[key]} but independent value={expected}")
                if int(actual.is_noise.sum()) != noise_count:
                    raise AssertionError(f"{config_id}: noise flags/count disagreement")
                expected_clustered_pct = 100.0 * (15000 - noise_count) / 15000
                expected_noise_pct = 100.0 * noise_count / 15000
                if not math.isclose(float(row.pct_observations_clustered), expected_clustered_pct, abs_tol=1e-10):
                    raise AssertionError(f"{config_id}: clustered percentage mismatch")
                if not math.isclose(float(row.pct_observations_noise), expected_noise_pct, abs_tol=1e-10):
                    raise AssertionError(f"{config_id}: noise percentage mismatch")
                reference_summary.append({"config_id": config_id, **expected_values, "assignment_partition_match": True})
                if (eps_km, min_samples, hours) in CONFIGS:
                    candidate_frames[config_id] = win_data

    # Independently audit source traceability across every original normalized row.
    trace = pd.read_csv(TRACE, dtype=str, keep_default_na=False)
    if len(trace) != len(source) or trace.source_row_number.duplicated().any():
        raise AssertionError("Traceability does not contain exactly one row per normalized source row")
    source_map = source.set_index("source_row_number").detection_id.astype(str)
    trace["source_row_number"] = pd.to_numeric(trace.source_row_number, errors="raise").astype(int)
    trace_map = trace.set_index("source_row_number").detection_id.astype(str)
    if not source_map.sort_index().equals(trace_map.sort_index()):
        raise AssertionError("Traceability source-row to detection_id mapping mismatch")
    if trace.is_canonical.astype(str).str.lower().eq("true").sum() != 15000:
        raise AssertionError("Traceability canonical count is not 15,000")
    if trace.duplicate_payload_conflict.astype(str).str.lower().eq("true").any():
        raise AssertionError("Traceability flags conflicting duplicate payloads")
    expected_canonical_rows = source.groupby("detection_id").source_row_number.min().to_dict()
    trace["canonical_source_row_number"] = pd.to_numeric(trace.canonical_source_row_number, errors="raise").astype(int)
    expected_by_trace = trace.detection_id.map(expected_canonical_rows)
    if not trace.canonical_source_row_number.equals(expected_by_trace.astype(int)):
        raise AssertionError("Traceability canonical source-row references do not select the lowest source row")
    trace_canonical_flags = trace.is_canonical.astype(str).str.lower().eq("true")
    if not trace_canonical_flags.equals(trace.source_row_number.eq(trace.canonical_source_row_number)):
        raise AssertionError("Traceability is_canonical flags disagree with canonical source-row references")
    duplicate_report = pd.read_csv(DUPLICATES)
    if len(duplicate_report) != 200 or not duplicate_report.payload_identical.astype(str).str.lower().eq("true").all():
        raise AssertionError("Duplicate inspection does not confirm 200 identical duplicate groups")

    cluster_table = pd.read_csv(CLUSTERS)
    assignment_cluster_counts = assignments.loc[assignments.dbscan_label >= 0].groupby(["config_id", "cluster_id"]).size().rename("assignment_count")
    if cluster_table.duplicated(["config_id", "cluster_id"]).any():
        raise AssertionError("Cluster summary has duplicate config/cluster IDs")
    clustered_summaries = cluster_table.set_index(["config_id", "cluster_id"])
    if set(assignment_cluster_counts.index) != set(clustered_summaries.index):
        raise AssertionError("Cluster summary cluster IDs do not match clustered assignments")
    for key, count in assignment_cluster_counts.items():
        if int(clustered_summaries.loc[key, "observation_count"]) != int(count):
            raise AssertionError(f"Cluster size mismatch for {key}")
    clustered_rows = assignments.loc[assignments.dbscan_label >= 0].merge(
        canonical[["source_row_number", "latitude", "longitude", "acq_datetime_utc", "frp_mw", "confidence_raw", "confidence_class", "satellite", "daynight"]],
        on="source_row_number", how="left", validate="many_to_one",
    )
    for (config_id, cluster_id), members in clustered_rows.groupby(["config_id", "cluster_id"], sort=False):
        saved = clustered_summaries.loc[(config_id, cluster_id)]
        clat, clon = float(members.latitude.mean()), float(members.longitude.mean())
        if not math.isclose(float(saved.centroid_latitude), clat, abs_tol=1e-10) or not math.isclose(float(saved.centroid_longitude), clon, abs_tol=1e-10):
            raise AssertionError(f"Cluster centroid mismatch for {(config_id, cluster_id)}")
        for col, expected in (("bbox_min_latitude", members.latitude.min()), ("bbox_max_latitude", members.latitude.max()), ("bbox_min_longitude", members.longitude.min()), ("bbox_max_longitude", members.longitude.max())):
            if not math.isclose(float(saved[col]), float(expected), abs_tol=1e-10):
                raise AssertionError(f"Cluster {col} mismatch for {(config_id, cluster_id)}")
        radius = float(haversine_array_km(members.latitude.to_numpy(float), members.longitude.to_numpy(float), clat, clon).max(initial=0.0))
        if not math.isclose(float(saved.max_distance_from_centroid_km), radius, rel_tol=1e-10, abs_tol=1e-9):
            raise AssertionError(f"Cluster centroid-radius mismatch for {(config_id, cluster_id)}")
        expected_first = members.acq_datetime_utc.min().strftime("%Y-%m-%dT%H:%M:%SZ")
        expected_last = members.acq_datetime_utc.max().strftime("%Y-%m-%dT%H:%M:%SZ")
        if str(saved.first_observation_utc) != expected_first or str(saved.last_observation_utc) != expected_last:
            raise AssertionError(f"Cluster temporal summary mismatch for {(config_id, cluster_id)}")
        frp = pd.to_numeric(members.frp_mw, errors="coerce")
        detail_counts = {
            "investigation_required_count": int(members.validation_status.eq("investigation_required").sum()),
            "outside_reference_bbox_count": int(members.outside_algeria_reference_bbox.sum()),
            "missing_frp_count": int(frp.isna().sum()),
            "negative_frp_sentinel_count": int((frp < 0).sum()),
            "positive_frp_count": int((frp > 0).sum()),
            "missing_confidence_count": int((members.confidence_raw.astype(str).str.strip().eq("") | members.confidence_class.astype(str).str.lower().eq("unknown")).sum()),
        }
        for col, expected in detail_counts.items():
            if int(saved[col]) != expected:
                raise AssertionError(f"Cluster {col} mismatch for {(config_id, cluster_id)}: {saved[col]} vs {expected}")
        for col, source_col in (("satellite_distribution_json", "satellite"), ("daynight_distribution_json", "daynight")):
            observed = members[source_col].astype(str).str.strip()
            if source_col == "daynight":
                observed = observed.str.upper()
            observed = observed.replace("", "")
            expected_distribution = {str(key): int(value) for key, value in observed.value_counts().sort_index().items()}
            saved_distribution = json.loads(saved[col])
            if saved_distribution != expected_distribution:
                raise AssertionError(f"Cluster {col} mismatch for {(config_id, cluster_id)}")

    footprints: list[dict[str, object]] = []
    candidate_summary_rows: list[dict[str, object]] = []
    for eps_km, min_samples, hours in CONFIGS:
        config_id = f"eps{int(eps_km)}km_ms{min_samples}_win{hours}h"
        data = candidate_frames[config_id].copy()
        config_status = assignments.loc[assignments.config_id == config_id, ["source_row_number", "validation_status"]]
        data = data.merge(config_status, on="source_row_number", how="left", validate="one_to_one")
        groups = data[data.dbscan_label >= 0].groupby(["window_id", "dbscan_label"], sort=True)
        cluster_count = 0
        radii = []
        max_widths, max_heights = [], []
        for (window_id, label), group in groups:
            cluster_count += 1
            center_lat, center_lon = float(group.latitude.mean()), float(group.longitude.mean())
            distances = haversine_array_km(group.latitude.to_numpy(float), group.longitude.to_numpy(float), center_lat, center_lon)
            radius = float(distances.max(initial=0.0))
            width_km = float(haversine_array_km(np.array([center_lat]), np.array([float(group.longitude.max())]), center_lat, float(group.longitude.min()))[0])
            height_km = float(haversine_array_km(np.array([float(group.latitude.max())]), np.array([center_lon]), float(group.latitude.min()), center_lon)[0])
            radii.append(radius); max_widths.append(width_km); max_heights.append(height_km)
            footprints.append({
                "config_id": config_id, "window_id": window_id, "dbscan_label": int(label),
                "cluster_id": f"{config_id}__{window_id}__cluster_{int(label)}", "observation_count": len(group),
                "centroid_latitude": center_lat, "centroid_longitude": center_lon,
                "bbox_min_latitude": float(group.latitude.min()), "bbox_min_longitude": float(group.longitude.min()),
                "bbox_max_latitude": float(group.latitude.max()), "bbox_max_longitude": float(group.longitude.max()),
                "max_distance_from_centroid_km": radius, "approx_bbox_width_km": width_km,
                "approx_bbox_height_km": height_km, "outside_reference_bbox_count": int(group.outside_algeria_reference_bbox.sum()),
                "investigation_required_count": int(group.validation_status.eq("investigation_required").sum()),
            })
        row = summary.loc[summary.config_id == config_id].iloc[0]
        candidate_summary_rows.append({
            "config_id": config_id, "eps_km": eps_km, "min_samples": min_samples, "temporal_window_hours": hours,
            "total_clusters": int(row.total_clusters), "total_clustered_observations": int(row.total_clustered_observations),
            "total_noise_observations": int(row.total_noise_observations), "noise_pct": 100 * float(row.total_noise_observations) / 15000,
            "max_cluster_size": int(row.max_cluster_size), "p95_cluster_centroid_radius_km": float(np.percentile(radii, 95)) if radii else 0,
            "max_cluster_centroid_radius_km": max(radii, default=0), "max_approx_bbox_width_km": max(max_widths, default=0),
            "max_approx_bbox_height_km": max(max_heights, default=0), "clusters_with_outside_bbox_observations": int(sum(item["config_id"] == config_id and item["outside_reference_bbox_count"] > 0 for item in footprints)),
        })
        make_svg_map(data, config_id, HERE / f"{config_id}_geographical_footprint.svg")

    pd.DataFrame(reference_summary).to_csv(HERE / "independent_36_config_verification.csv", index=False)
    pd.DataFrame(footprints).to_csv(HERE / "candidate_cluster_footprints.csv", index=False)
    pd.DataFrame(candidate_summary_rows).to_csv(HERE / "candidate_configuration_comparison.csv", index=False)
    make_comparison_svg(candidate_summary_rows, HERE / "candidate_configuration_comparison.svg")

    result = {
        "normalized_rows": len(source), "canonical_observations": len(canonical),
        "duplicate_groups": len(duplicate_ids), "conflicting_duplicate_groups": len(conflicting_duplicate_ids),
        "input_sha256": source_sha, "metadata_sha256_match": source_sha == EXPECTED_SHA256,
        "configurations_declared": len(expected_ids), "configurations_independently_recomputed": len(reference_summary),
        "assignment_rows": len(assignments), "assignment_partitions_matching_sklearn_haversine": sum(bool(r["assignment_partition_match"]) for r in reference_summary),
        "traceability_rows": len(trace), "cluster_summary_rows": len(cluster_table),
        "outside_reference_bbox_canonical": int(outside_by_row.sum()),
        "cluster_summary_geometry_temporal_checks": len(clustered_summaries),
        "candidate_configurations": [r["config_id"] for r in candidate_summary_rows],
        "candidate_comparison": candidate_summary_rows,
    }
    (HERE / "phase2_audit_results.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    if source_sha != EXPECTED_SHA256:
        raise AssertionError(f"Input SHA-256 mismatch: {source_sha}")
    return result


if __name__ == "__main__":
    print(json.dumps(run_audit(), indent=2))
