"""Generate deterministic, traceable Phase 4 P01 hypothesis assessments."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import sys
import tempfile
from collections import Counter, defaultdict
from datetime import timedelta
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import pandas as pd
from pyproj import Transformer
import shapely
from shapely.geometry import Point, box, shape

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from intelligence.fire.investigation import (  # noqa: E402
    HYPOTHESES, InvestigationRules, evaluate_event,
)

P01 = ROOT / "data/03_MODULE_DATA/P01_FIREFINGERPRINT"
PHASE2 = P01 / "experiments/DBSCAN_SENSITIVITY"
PHASE3 = P01 / "experiments/PHASE3_TEMPORAL_PERSISTENCE"
DEFAULT_OUTPUT = P01 / "experiments/PHASE4_HYPOTHESIS_INVESTIGATION"
NORMALIZED = ROOT / "data/02_PROCESSED_DATA/ORGANIZER/TRACK2_EARTHWATCH/firms_thermal_detections_normalized.csv"
GEOFABRIK = ROOT / "data/02_PROCESSED_DATA/GEOSPATIAL/algeria_geofabrik_processed.gpkg"
GEOFABRIK_METADATA = ROOT / "data/02_PROCESSED_DATA/GEOSPATIAL/algeria_geofabrik_processed.metadata.json"
EONET = ROOT / "data/02_PROCESSED_DATA/ORGANIZER/TRACK2_EARTHWATCH/eonet_curated_events_normalized.json"
EONET_METADATA = ROOT / "data/02_PROCESSED_DATA/ORGANIZER/TRACK2_EARTHWATCH/eonet_curated_events_metadata.json"
AGRICULTURAL_CLASSES = {"farmland", "orchard", "vineyard", "farmyard", "allotments"}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _atomic_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass
        raise


def _write_csv(path: Path, rows: list[dict[str, Any]], columns: list[str]) -> None:
    if not columns:
        raise ValueError(f"CSV schema is required: {path}")
    from io import StringIO
    buffer = StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=columns, extrasaction="ignore", lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    _atomic_text(path, buffer.getvalue())


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def _utm_epsg(lat: float, lon: float) -> int:
    zone = max(1, min(60, int(math.floor((lon + 180) / 6)) + 1))
    return (32600 if lat >= 0 else 32700) + zone


def _project_geometry(geom: Any, transformer: Transformer) -> Any:
    def project(coords: np.ndarray) -> np.ndarray:
        x, y = transformer.transform(coords[:, 0], coords[:, 1])
        return np.column_stack((x, y))
    return shapely.transform(geom, project)


def _nearby_context(
    nodes: list[dict[str, str]],
    gdf: gpd.GeoDataFrame,
    layer: str,
    radius_km: float,
) -> list[dict[str, Any]]:
    """Find positive feature matches using local UTM distances; never infer absence."""
    if gdf.empty:
        return []
    spatial_index = gdf.sindex
    found: dict[str, dict[str, Any]] = {}
    for node in nodes:
        lat, lon = float(node["centroid_latitude"]), float(node["centroid_longitude"])
        epsg = _utm_epsg(lat, lon)
        transformer = Transformer.from_crs("EPSG:4326", f"EPSG:{epsg}", always_xy=True)
        point = Point(*transformer.transform(lon, lat))
        lat_delta = radius_km / 110.574
        lon_delta = radius_km / max(5.0, 111.320 * math.cos(math.radians(lat)))
        query = box(lon - lon_delta, lat - lat_delta, lon + lon_delta, lat + lat_delta)
        positions = spatial_index.query(query)
        for pos in positions:
            feature = gdf.iloc[int(pos)]
            geom = feature.geometry
            if geom is None or geom.is_empty:
                continue
            projected = _project_geometry(geom, transformer)
            distance_km = point.distance(projected) / 1000.0
            if distance_km > radius_km:
                continue
            osm_id = str(feature.get("osm_id", ""))
            category = str(feature.get("category", feature.get("fclass", "")) or "")
            key = f"{layer}|{osm_id}|{category}"
            candidate = {
                "layer": layer, "osm_id": osm_id, "category": category,
                "name": str(feature.get("name", "") or ""),
                "distance_km": round(float(distance_km), 4),
                "cluster_id": node["cluster_id"],
            }
            previous = found.get(key)
            if previous is None or candidate["distance_km"] < previous["distance_km"]:
                found[key] = candidate
    return sorted(found.values(), key=lambda x: (x["layer"], x["distance_km"], x["osm_id"]))


def _eonet_matches(
    event: dict[str, str], nodes: list[dict[str, str]], eonet_obj: dict[str, Any], rules: InvestigationRules
) -> list[dict[str, Any]]:
    from datetime import datetime, timezone
    start = pd.to_datetime(event["first_observation_utc"], utc=True).to_pydatetime()
    end = pd.to_datetime(event["last_observation_utc"], utc=True).to_pydatetime()
    tolerance = timedelta(hours=rules.eonet_temporal_tolerance_hours)
    event_points = []
    for node in nodes:
        lat, lon = float(node["centroid_latitude"]), float(node["centroid_longitude"])
        transformer = Transformer.from_crs("EPSG:4326", f"EPSG:{_utm_epsg(lat, lon)}", always_xy=True)
        event_points.append((node, Point(*transformer.transform(lon, lat)), transformer))
    matches = []
    for item in eonet_obj.get("events", []):
        if "wildfires" not in item.get("category_ids", []):
            continue
        for geom_record in item.get("geometry", []):
            stamp = geom_record.get("date_utc")
            if not stamp:
                continue
            try:
                moment = pd.to_datetime(stamp, utc=True).to_pydatetime()
            except (TypeError, ValueError):
                continue
            if moment < start - tolerance or moment > end + tolerance:
                continue
            try:
                geom = shape({"type": geom_record["type"], "coordinates": geom_record["coordinates"]})
            except (KeyError, TypeError, ValueError):
                continue
            if geom.is_empty:
                continue
            for node, point, transformer in event_points:
                projected = _project_geometry(geom, transformer)
                distance = point.distance(projected) / 1000.0
                if distance <= rules.eonet_proximity_km:
                    matches.append({
                        "event_id": item.get("id", ""), "title": item.get("title", ""),
                        "date_utc": stamp, "distance_km": round(float(distance), 4),
                        "cluster_id": node["cluster_id"],
                        "source_file": item.get("source_file", "eonet_curated_events_5000.json"),
                    })
                    break
    unique = {m["event_id"]: m for m in matches}
    return sorted(unique.values(), key=lambda m: (m["distance_km"], m["event_id"]))


def _event_metrics(event_id: str, nodes: list[dict[str, str]], observations: list[dict[str, str]], event_windows: list[dict[str, str]]) -> tuple[dict[str, Any], dict[str, tuple[str, ...]]]:
    det_ids = tuple(sorted({r["detection_id"] for r in observations if r.get("detection_id")}))
    source_rows = tuple(sorted({s for r in observations for s in str(r.get("source_row_numbers_all", r.get("source_row_number", ""))).split("|") if s}))
    cluster_ids = tuple(sorted({n["cluster_id"] for n in nodes}))
    by_node: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in observations:
        by_node[row.get("cluster_id", "")].append(row)
    def subset(test):
        rows = [r for r in observations if test(r)]
        return tuple(sorted({r["detection_id"] for r in rows if r.get("detection_id")})), tuple(sorted({s for r in rows for s in str(r.get("source_row_numbers_all", r.get("source_row_number", ""))).split("|") if s}))
    investigation_rows = subset(lambda r: r.get("validation_status") == "investigation_required")
    unknown_rows = subset(lambda r: str(r.get("confidence_class", "")).lower() in ("", "unknown"))
    missing_frp_rows = subset(lambda r: r.get("frp_mw", "") == "")
    negative_frp_rows = subset(lambda r: _float(r.get("frp_mw")) is not None and _float(r.get("frp_mw")) < 0)
    conflict_rows = subset(lambda r: str(r.get("duplicate_payload_conflict", "")).lower() in ("true", "1"))
    duplicate_rows = [r for r in observations if r.get("duplicate_group_id")]
    duplicate_groups = {r["duplicate_group_id"] for r in duplicate_rows}
    duplicate_ids, duplicate_sources = subset(lambda r: bool(r.get("duplicate_group_id")))
    positive_frp_rows = subset(lambda r: _float(r.get("frp_mw")) is not None and _float(r.get("frp_mw")) > 0)
    frps = [_float(r.get("frp_mw")) for r in observations]
    positive_frps = [v for v in frps if v is not None and v > 0]
    by_date = {str(r.get("acq_datetime_utc", ""))[:10] for r in observations if r.get("acq_datetime_utc")}
    per_node_medians = []
    for node in sorted(nodes, key=lambda n: n.get("first_observation_utc", "")):
        values = [v for r in by_node[node["cluster_id"]] if (v := _float(r.get("frp_mw"))) is not None and v > 0]
        if values:
            per_node_medians.append(float(pd.Series(values).median()))
    trend = "unknown" if len(per_node_medians) < 2 else "increasing" if per_node_medians[-1] > per_node_medians[0] else "decreasing" if per_node_medians[-1] < per_node_medians[0] else "stable"
    window_changes = [r.get("footprint_trend", "") for r in event_windows]
    metrics = {
        "cluster_node_count": len(nodes), "observation_count": len(observations),
        "distinct_utc_dates": len(by_date), "unique_detection_count": len(det_ids),
        "investigation_required_count": len(investigation_rows[0]),
        "unknown_confidence_count": len(unknown_rows[0]), "missing_frp_count": len(missing_frp_rows[0]),
        "negative_frp_count": len(negative_frp_rows[0]), "duplicate_payload_conflict_count": len(conflict_rows[0]),
        "duplicate_group_count": len(duplicate_groups),
        "duplicate_extra_source_rows": sum(max(0, int(_float(r.get("duplicate_group_size")) or 1) - 1) for r in duplicate_rows),
        "positive_frp_count": len(positive_frps),
        "positive_frp_median_mw": round(float(pd.Series(positive_frps).median()), 5) if positive_frps else None,
        "positive_frp_max_mw": round(float(max(positive_frps)), 5) if positive_frps else None,
        "positive_frp_first_to_last_node_trend": trend,
        "footprint_expansion_windows": sum(x == "expansion" for x in window_changes),
        "footprint_contraction_windows": sum(x == "contraction" for x in window_changes),
        "footprint_stable_windows": sum(x == "stable" for x in window_changes),
        "duplicate_group_count_distinct": len(duplicate_groups),
    }
    trace = {
        "event": det_ids, "rows": source_rows, "clusters": cluster_ids,
        "positive_frp": positive_frp_rows[0], "positive_frp_rows": positive_frp_rows[1],
        "investigation_required_count": investigation_rows[0], "investigation_required_count_rows": investigation_rows[1],
        "unknown_confidence_count": unknown_rows[0], "unknown_confidence_count_rows": unknown_rows[1],
        "missing_frp_count": missing_frp_rows[0], "missing_frp_count_rows": missing_frp_rows[1],
        "negative_frp_count": negative_frp_rows[0], "negative_frp_count_rows": negative_frp_rows[1],
        "duplicate_payload_conflict_count": conflict_rows[0], "duplicate_payload_conflict_count_rows": conflict_rows[1],
        "duplicate_group_count": duplicate_ids, "duplicate_group_count_rows": duplicate_sources,
    }
    return metrics, trace


def _float(value: Any) -> float | None:
    try:
        if value in (None, ""):
            return None
        result = float(value)
        return result if math.isfinite(result) else None
    except (TypeError, ValueError):
        return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--overwrite", action="store_true", help="Replace only the generated Phase 4 outputs")
    parser.add_argument("--context-radius-km", type=float, default=2.0)
    parser.add_argument("--eonet-radius-km", type=float, default=5.0)
    parser.add_argument("--eonet-time-tolerance-hours", type=float, default=24.0)
    parser.add_argument("--persistent-min-cluster-nodes", type=int, default=3)
    parser.add_argument("--persistent-min-observations", type=int, default=10)
    args = parser.parse_args()
    if args.output_dir.exists() and any(args.output_dir.iterdir()) and not args.overwrite:
        parser.error(f"Refusing to overwrite non-empty output directory: {args.output_dir}")
    required = [
        NORMALIZED, GEOFABRIK, GEOFABRIK_METADATA, EONET, EONET_METADATA,
        PHASE3 / "temporal_event_summaries.csv", PHASE3 / "temporal_cluster_nodes.csv",
        PHASE3 / "temporal_observation_membership.csv", PHASE3 / "temporal_noise_observations.csv",
        PHASE3 / "temporal_event_windows.csv", PHASE3 / "phase3_input_integrity.json",
    ]
    missing = [str(path) for path in required if not path.is_file()]
    if missing:
        parser.error("Missing required processed/input artifacts: " + ", ".join(missing))
    rules = InvestigationRules(
        context_proximity_km=args.context_radius_km, eonet_proximity_km=args.eonet_radius_km,
        eonet_temporal_tolerance_hours=args.eonet_time_tolerance_hours,
        persistent_min_cluster_nodes=args.persistent_min_cluster_nodes,
        persistent_min_observations=args.persistent_min_observations,
    )
    phase2_integrity = json.loads((PHASE3 / "phase3_input_integrity.json").read_text(encoding="utf-8"))
    if not phase2_integrity.get("all_protected_inputs_unchanged"):
        parser.error("Phase 3 integrity report does not verify the Phase 1/2 source files")
    phase3_sources = [PHASE3 / name for name in (
        "temporal_event_summaries.csv", "temporal_cluster_nodes.csv",
        "temporal_observation_membership.csv", "temporal_noise_observations.csv",
        "temporal_event_windows.csv", "phase3_input_integrity.json")]
    phase3_hash_before = {p.name: _sha256(p) for p in phase3_sources}

    events = _rows(PHASE3 / "temporal_event_summaries.csv")
    nodes = _rows(PHASE3 / "temporal_cluster_nodes.csv")
    observations = _rows(PHASE3 / "temporal_observation_membership.csv")
    noise = _rows(PHASE3 / "temporal_noise_observations.csv")
    event_windows = _rows(PHASE3 / "temporal_event_windows.csv")
    event_ids = {r["event_id"] for r in events}
    if not event_ids or any(r.get("event_id") not in event_ids for r in nodes + event_windows):
        parser.error("Phase 3 event/node/window references are incomplete or inconsistent")

    # Verify phase 3 member/noise source rows against the normalized P01 source.
    normalized = _rows(NORMALIZED)
    normalized_keys = {(r.get("detection_id", ""), r.get("source_row_number", "")) for r in normalized}
    for row in observations + noise:
        if (row.get("detection_id", ""), row.get("source_row_number", "")) not in normalized_keys:
            parser.error(f"Phase 3 row has no normalized-source match: {row.get('detection_id')} row {row.get('source_row_number')}")

    event_nodes: dict[str, list[dict[str, str]]] = defaultdict(list)
    event_members: dict[str, list[dict[str, str]]] = defaultdict(list)
    event_win: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in nodes: event_nodes[row["event_id"]].append(row)
    for row in observations: event_members[row["event_id"]].append(row)
    for row in event_windows: event_win[row["event_id"]].append(row)

    # Load only verified processed geographical inputs; no raw Geofabrik input is opened.
    forest = gpd.read_file(GEOFABRIK, layer="forests", columns=["osm_id", "name", "category", "geometry"])
    landuse = gpd.read_file(GEOFABRIK, layer="landuse", columns=["osm_id", "name", "category", "geometry"])
    settlement = gpd.read_file(GEOFABRIK, layer="settlements", columns=["osm_id", "name", "category", "geometry"])
    eonet_obj = json.loads(EONET.read_text(encoding="utf-8"))

    assessments: list[dict[str, Any]] = []
    evidence_rows: list[dict[str, Any]] = []
    context_rows: list[dict[str, Any]] = []
    all_context_matches: dict[str, list[dict[str, Any]]] = {}
    metrics_by_event: dict[str, dict[str, Any]] = {}
    for event in sorted(events, key=lambda r: r["event_id"]):
        event_id = event["event_id"]
        event_node_rows = event_nodes[event_id]
        member_rows = event_members[event_id]
        metrics, trace = _event_metrics(event_id, event_node_rows, member_rows, event_win[event_id])
        metrics_by_event[event_id] = metrics
        forest_matches = _nearby_context(event_node_rows, forest, "forests", rules.context_proximity_km)
        land_matches = _nearby_context(event_node_rows, landuse, "landuse", rules.context_proximity_km)
        context_matches = forest_matches + land_matches
        all_context_matches[event_id] = context_matches
        eonet_matches = _eonet_matches(event, event_node_rows, eonet_obj, rules)
        context_rows.append({
            "event_id": event_id, **metrics,
            "nearby_forest_feature_count": len(forest_matches),
            "nearest_forest_distance_km": min((m["distance_km"] for m in forest_matches), default=""),
            "nearby_agricultural_landuse_count": sum(m["category"] in AGRICULTURAL_CLASSES for m in land_matches),
            "nearest_agricultural_landuse_distance_km": min((m["distance_km"] for m in land_matches if m["category"] in AGRICULTURAL_CLASSES), default=""),
            "nearby_industrial_landuse_count": sum(m["category"] == "industrial" for m in land_matches),
            "nearest_industrial_landuse_distance_km": min((m["distance_km"] for m in land_matches if m["category"] == "industrial"), default=""),
            "nearby_mapped_settlement_count": len(_nearby_context(event_node_rows, settlement, "settlements", rules.context_proximity_km)),
            "curated_eonet_wildfire_match_count": len(eonet_matches),
            "geofabrik_context_note": "Processed OSM/Geofabrik data is incomplete; only positive mapped matches are used. No nearby match remains UNKNOWN.",
            "eonet_provenance_note": "Curated/simulated organizer EONET-like data; not a live or independent confirmation.",
        })
        result = evaluate_event(event_id=event_id, metrics=metrics, contextual_matches=context_matches,
                                eonet_matches=eonet_matches, trace=trace, rules=rules)
        assessments.extend(a.to_row() for a in result)
        for assessment in result:
            for polarity, items in (("supporting", assessment.supporting_evidence),
                                    ("contradicting", assessment.contradicting_evidence),
                                    ("missing", assessment.missing_evidence)):
                for evidence in items:
                    evidence_rows.append({
                        "evidence_id": evidence.evidence_id, "event_id": evidence.event_id,
                        "hypothesis_id": evidence.hypothesis_id, "polarity": polarity,
                        "strength": evidence.strength, "rule_id": evidence.rule_id,
                        "description": evidence.description, "source": evidence.source,
                        "detection_ids": "|".join(evidence.detection_ids),
                        "source_row_numbers": "|".join(evidence.source_row_numbers),
                        "cluster_ids": "|".join(evidence.cluster_ids),
                        "context_feature_id": evidence.context_feature_id,
                        "context_feature_category": evidence.context_feature_category,
                        "context_feature_name": evidence.context_feature_name,
                        "distance_km": "" if evidence.distance_km is None else evidence.distance_km,
                    })

    # Retain all DBSCAN noise rows, with an explicit disposition and no false event ID.
    noise_retained = [{**r, "phase4_disposition": "retained_unassigned_noise_no_phase3_event_link", "event_id": ""} for r in noise]
    output = args.output_dir
    output.mkdir(parents=True, exist_ok=True)
    assessment_cols = ["event_id", "hypothesis_id", "status", "supporting_evidence_count", "contradicting_evidence_count", "missing_evidence_count", "supporting_evidence_json", "contradicting_evidence_json", "missing_evidence_json"]
    evidence_cols = ["evidence_id", "event_id", "hypothesis_id", "polarity", "strength", "rule_id", "description", "source", "detection_ids", "source_row_numbers", "cluster_ids", "context_feature_id", "context_feature_category", "context_feature_name", "distance_km"]
    noise_cols = list(noise[0].keys()) + ["phase4_disposition", "event_id"] if noise else ["detection_id", "source_row_number", "source_row_numbers_all", "duplicate_group_id", "duplicate_group_size", "quality_flags", "validation_status", "latitude", "longitude", "acq_datetime_utc", "phase4_disposition", "event_id"]
    _write_csv(output / "event_hypothesis_assessments.csv", assessments, assessment_cols)
    _write_csv(output / "hypothesis_evidence_traceability.csv", evidence_rows, evidence_cols)
    _write_csv(output / "event_context_summary.csv", context_rows, list(context_rows[0].keys()))
    _write_csv(output / "unassigned_noise_observations.csv", noise_retained, noise_cols)

    eonet_meta = json.loads(EONET_METADATA.read_text(encoding="utf-8"))
    geo_meta = json.loads(GEOFABRIK_METADATA.read_text(encoding="utf-8"))
    thermal_times = pd.to_datetime(
        pd.Series([row.get("acq_datetime_utc", "") for row in normalized]),
        utc=True, errors="coerce",
    ).dropna()
    eonet_times = [
        pd.to_datetime(g.get("date_utc"), utc=True, errors="coerce")
        for item in eonet_obj.get("events", []) for g in item.get("geometry", []) if g.get("date_utc")
    ]
    eonet_times = [t for t in eonet_times if not pd.isna(t)]
    baseline_path = PHASE2 / "QA_VISUALIZATIONS/original_artifact_hashes_closeout.json"
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))["sha256"]
    phase1_phase2_current = {
        "normalized_csv": _sha256(NORMALIZED),
        "dbscan_assignments": _sha256(PHASE2 / "dbscan_assignments.csv"),
        "dbscan_cluster_summary": _sha256(PHASE2 / "dbscan_cluster_summary.csv"),
        "dbscan_experiment_metadata": _sha256(PHASE2 / "dbscan_experiment_metadata.json"),
    }
    baseline_keys = {
        "normalized_csv": "data\\02_PROCESSED_DATA\\ORGANIZER\\TRACK2_EARTHWATCH\\firms_thermal_detections_normalized.csv",
        "dbscan_assignments": "data\\03_MODULE_DATA\\P01_FIREFINGERPRINT\\experiments\\DBSCAN_SENSITIVITY\\dbscan_assignments.csv",
        "dbscan_cluster_summary": "data\\03_MODULE_DATA\\P01_FIREFINGERPRINT\\experiments\\DBSCAN_SENSITIVITY\\dbscan_cluster_summary.csv",
        "dbscan_experiment_metadata": "data\\03_MODULE_DATA\\P01_FIREFINGERPRINT\\experiments\\DBSCAN_SENSITIVITY\\dbscan_experiment_metadata.json",
    }
    phase1_phase2_matches = {k: value == baseline.get(baseline_keys[k]) for k, value in phase1_phase2_current.items()}
    phase3_hash_after = {p.name: _sha256(p) for p in phase3_sources}
    phase3_unchanged = phase3_hash_before == phase3_hash_after
    integrity = {
        "phase1_phase2_sha256": phase1_phase2_current,
        "phase1_phase2_matches_closeout": phase1_phase2_matches,
        "phase3_input_sha256_before": phase3_hash_before,
        "phase3_input_sha256_after": phase3_hash_after,
        "phase3_inputs_unchanged_during_run": phase3_unchanged,
        "all_protected_inputs_unchanged": all(phase1_phase2_matches.values()) and phase3_unchanged,
        "geofabrik_context": {"path": str(GEOFABRIK.relative_to(ROOT)), "file_size_bytes": GEOFABRIK.stat().st_size,
                               "metadata_path": str(GEOFABRIK_METADATA.relative_to(ROOT)),
                               "source": geo_meta.get("source", {}).get("provider", "unknown"),
                               "documented_input_sha256": geo_meta.get("source", {}).get("gpkg_sha256", ""),
                               "layers_used": ["forests", "landuse", "settlements"],
                               "layer_coverage_wgs84": {
                                   "forests": {"features": len(forest), "bounds_lon_lat": [round(float(v), 6) for v in forest.total_bounds]},
                                   "landuse": {"features": len(landuse), "bounds_lon_lat": [round(float(v), 6) for v in landuse.total_bounds]},
                                   "settlements": {"features": len(settlement), "bounds_lon_lat": [round(float(v), 6) for v in settlement.total_bounds]},
                               },
                               "coverage_note": "Bounds show the observed extent, not complete national coverage; missing features remain unknown."},
        "eonet_context": {"path": str(EONET.relative_to(ROOT)), "events": eonet_meta.get("events_normalized"),
                          "curated_or_simulated": True,
                          "geometry_date_range_utc": [str(min(eonet_times)), str(max(eonet_times))] if eonet_times else []},
        "normalized_thermal": {"rows": len(normalized),
                               "observation_date_range_utc": [str(thermal_times.min()), str(thermal_times.max())] if not thermal_times.empty else []},
    }
    if not integrity["all_protected_inputs_unchanged"]:
        raise RuntimeError("A protected Phase 1/2/3 input changed or failed its recorded integrity check")
    _atomic_text(output / "phase4_input_integrity.json", json.dumps(integrity, indent=2, ensure_ascii=False) + "\n")

    rules_payload = {
        "rules": rules.to_dict(),
        "hypotheses": list(HYPOTHESES),
        "statuses": ["SUPPORTED_BY_EVIDENCE", "WEAK_EVIDENCE", "CONTRADICTED_BY_EVIDENCE", "INSUFFICIENT_EVIDENCE"],
        "agricultural_landuse_categories": sorted(AGRICULTURAL_CLASSES),
        "industrial_landuse_categories": ["industrial"],
        "geographic_method": "local UTM projection selected by event centroid; distances in kilometres; positive mapped matches only",
        "missing_context_policy": "unknown; absence of an OSM feature is not evidence of real-world absence",
        "eonet_policy": "curated/simulated evidence only; weak context, not live or independent confirmation",
        "no_probability_or_ranking": True,
    }
    _atomic_text(output / "phase4_investigation_rules.json", json.dumps(rules_payload, indent=2, ensure_ascii=False) + "\n")
    render_status_matrix(assessments, output / "phase4_hypothesis_matrix.svg")
    render_evidence_counts(assessments, output / "phase4_evidence_counts.svg")
    report = make_report(events, assessments, context_rows, len(noise), len(observations), integrity, rules_payload)
    _atomic_text(output / "PHASE4_HYPOTHESIS_INVESTIGATION_REPORT.md", report)
    validate_outputs(output, len(events), len(noise))
    print(json.dumps({"output_dir": str(output), "events": len(events), "assessments": len(assessments),
                      "evidence_rows": len(evidence_rows), "context_rows": len(context_rows),
                      "noise_rows_retained": len(noise_retained), "phase1_phase2_phase3_inputs_unchanged": integrity["all_protected_inputs_unchanged"]}, indent=2))
    return 0


def _status_distribution(rows: list[dict[str, Any]]) -> dict[str, int]:
    return dict(sorted(Counter(row["status"] for row in rows).items()))


def render_status_matrix(rows: list[dict[str, Any]], path: Path) -> None:
    from xml.sax.saxutils import escape
    order = {h: i for i, h in enumerate(HYPOTHESES)}
    events = sorted({r["event_id"] for r in rows})
    by_key = {(r["event_id"], r["hypothesis_id"]): r for r in rows}
    colors = {"SUPPORTED_BY_EVIDENCE": "#8ecf9a", "WEAK_EVIDENCE": "#f3d274", "CONTRADICTED_BY_EVIDENCE": "#e8a09a", "INSUFFICIENT_EVIDENCE": "#cbd3dc"}
    width, height, left, top, cellw, cellh = 1120, max(430, 130 + 48 * len(events)), 250, 105, 205, 42
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">', '<rect width="100%" height="100%" fill="#fff"/>', '<text x="32" y="36" font-family="sans-serif" font-size="21" font-weight="bold">P01 Four-Hypothesis Evidence Matrix</text>', '<text x="32" y="62" font-family="sans-serif" font-size="12">Evidence statuses only; not a classification, probability, or ranking.</text>']
    for hyp, idx in order.items():
        x = left + idx * cellw + cellw / 2
        parts.append(f'<text x="{x}" y="90" text-anchor="middle" font-family="sans-serif" font-size="13" font-weight="bold">{escape(hyp.replace("_", " "))}</text>')
    for i, event in enumerate(events):
        y = top + i * cellh
        parts.append(f'<text x="{left-12}" y="{y+25}" text-anchor="end" font-family="sans-serif" font-size="12">{escape(event)}</text>')
        for hyp, idx in order.items():
            row = by_key[(event, hyp)]; x = left + idx * cellw
            status = row["status"]
            text = {"SUPPORTED_BY_EVIDENCE": "SUPPORTED", "WEAK_EVIDENCE": "WEAK", "CONTRADICTED_BY_EVIDENCE": "CONTRADICTED", "INSUFFICIENT_EVIDENCE": "INSUFFICIENT"}[status]
            parts.append(f'<rect x="{x+4}" y="{y+3}" width="{cellw-8}" height="{cellh-6}" rx="5" fill="{colors[status]}" stroke="#65717d"/><text x="{x+cellw/2}" y="{y+25}" text-anchor="middle" font-family="sans-serif" font-size="11">{text}</text>')
    parts.append(f'<text x="32" y="{height-28}" font-family="sans-serif" font-size="11">Mapped context and curated events are incomplete; missing evidence remains unknown. OSM features do not confirm fire activity.</text>')
    parts.append('</svg>')
    _atomic_text(path, "\n".join(parts))


def render_evidence_counts(rows: list[dict[str, Any]], path: Path) -> None:
    from xml.sax.saxutils import escape
    counts = {hyp: {pol: sum(int(r["hypothesis_id"] == hyp) for r in rows if int(r[pol + "_evidence_count"]) > 0) for pol in ("supporting", "contradicting", "missing")} for hyp in HYPOTHESES}
    maxn = max((v for c in counts.values() for v in c.values()), default=1) or 1
    width, height = 1000, 420
    colors = {"supporting": "#3c8d58", "contradicting": "#bf5148", "missing": "#778797"}
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">', '<rect width="100%" height="100%" fill="#fff"/>', '<text x="30" y="34" font-family="sans-serif" font-size="20" font-weight="bold">Evidence coverage by hypothesis</text>', '<text x="30" y="57" font-family="sans-serif" font-size="12">Number of events with at least one evidence item of each type; counts are not scores.</text>']
    for hidx, hyp in enumerate(HYPOTHESES):
        y = 105 + hidx * 68
        parts.append(f'<text x="30" y="{y+16}" font-family="sans-serif" font-size="12">{escape(hyp)}</text>')
        for pidx, pol in enumerate(("supporting", "contradicting", "missing")):
            count = counts[hyp][pol]; barw = 520 * count / maxn
            yy = y + pidx * 15
            parts.append(f'<rect x="300" y="{yy}" width="{barw:.1f}" height="11" fill="{colors[pol]}"/><text x="{310+barw:.1f}" y="{yy+10}" font-family="sans-serif" font-size="10">{pol}: {count}</text>')
    parts.append('<text x="30" y="390" font-family="sans-serif" font-size="11">Evidence item presence varies by event; this chart does not rank or select hypotheses.</text>')
    parts.append('</svg>')
    _atomic_text(path, "\n".join(parts))


def make_report(events: list[dict[str, str]], assessments: list[dict[str, Any]], contexts: list[dict[str, Any]], noise_count: int, member_count: int, integrity: dict[str, Any], rules: dict[str, Any]) -> str:
    lines = [
        "# Phase 4 Hypothesis Investigation Report", "",
        "## Run summary", "",
        f"- Phase 3 temporal events assessed: {len(events)}.",
        f"- Event/hypothesis assessments: {len(assessments)} (four per event).",
        f"- Phase 3 clustered observations retained with traceability: {member_count}.",
        f"- DBSCAN noise observations retained separately and unassigned to events: {noise_count}.",
        f"- Traceable evidence findings: {sum(r['supporting_evidence_count'] + r['contradicting_evidence_count'] + r['missing_evidence_count'] for r in assessments)}.",
        f"- Protected Phase 1/2/3 input integrity verified: {integrity['all_protected_inputs_unchanged']}.",
        "", "## Event-by-hypothesis status", "",
        "| Event | H1 WILDFIRE | H2 AGRICULTURAL_BURNING | H3 INDUSTRIAL_HEAT | H4 ISOLATED_ANOMALY |",
        "|---|---|---|---|---|",
    ]
    by_event = defaultdict(dict)
    for row in assessments: by_event[row["event_id"]][row["hypothesis_id"]] = row["status"]
    for event_id in sorted(by_event):
        lines.append("| " + event_id + " | " + " | ".join(by_event[event_id][h] for h in HYPOTHESES) + " |")
    lines.extend([
        "", "Statuses describe the supplied evidence only. Multiple hypotheses remain possible. No probability, calibrated confidence, final ranking, or classifier is produced.",
        "", "## Data sources and coverage", "",
        "- Phase 1 normalized organizer thermal observations, cross-checked by detection ID and canonical source row.",
        "- Phase 2 assignments/cluster summaries through the Phase 3 event, cluster-node, membership, noise, and event-window outputs.",
        "- `algeria_geofabrik_processed.gpkg`, actual processed file, layers `forests`, `landuse`, and `settlements`; source and processing provenance are recorded in the accompanying metadata. It is incomplete OSM coverage, not an authoritative land-cover or industrial-facility inventory.",
        "- Organizer EONET-like context: 5,000 records, explicitly curated/simulated and not live. Matching wildfire-category geometries are weak contextual evidence, not independent confirmation.",
        f"- Normalized thermal observations cover {integrity['normalized_thermal']['observation_date_range_utc'][0]} through {integrity['normalized_thermal']['observation_date_range_utc'][1]} UTC; curated EONET-like geometry dates cover {integrity['eonet_context']['geometry_date_range_utc'][0]} through {integrity['eonet_context']['geometry_date_range_utc'][1]} UTC.",
        "- The documented 5.7 MB Algiers sample GeoPackage was inspected but not used for event matches because none of the seven event mean centers fell inside its sample bbox. The broader processed GeoPackage was present and used for positive matches only. Its layer extents and feature counts are recorded in `phase4_input_integrity.json`.",
        "- Historical NASA FIRMS is not used as corroboration because its available processed archive is temporally different from the Phase 1 observations.",
        "", "## Method and interpretation", "",
        f"Rules and thresholds are recorded in `phase4_investigation_rules.json`. Context proximity uses {rules['rules']['context_proximity_km']} km for OSM features and {rules['rules']['eonet_proximity_km']} km plus a {rules['rules']['eonet_temporal_tolerance_hours']} hour temporal tolerance for curated event context.",
        "Geographic distances are calculated after projecting each candidate into the local UTM zone selected for the observation centroid. Only positive nearby mapped features generate land-context findings. Missing features, out-of-coverage locations, and absent facility inventories remain unknown; none are used as contradiction evidence.",
        "FRP summaries are descriptive measurements. Confidence remains ordinal. Quality flags, investigation-required status, duplicate groups, detection IDs, canonical source rows, all duplicate source-row lists, and cluster references are preserved in evidence traceability. Identical duplicate rows are not counted as independent thermal activity.",
        "The isolated-anomaly hypothesis receives review evidence from quality indicators and sparse-event rules; repeated temporal observations can contradict a strictly isolated interpretation. Quality flags are not proof of a physical anomaly.",
        "No event is called a confirmed wildfire. A curated EONET match, mapped vegetation, agricultural land-use, or industrial land-use does not establish the source of heat. Phase 3 non-reobservation is not interpreted as extinguishment.",
        "", "## Actual contextual findings", "",
        "| Event | Nearby forest features | Nearby agricultural land-use | Nearby industrial land-use | Curated wildfire-category matches |",
        "|---|---:|---:|---:|---:|",
    ])
    for row in contexts:
        lines.append(f"| {row['event_id']} | {row['nearby_forest_feature_count']} | {row['nearby_agricultural_landuse_count']} | {row['nearby_industrial_landuse_count']} | {row['curated_eonet_wildfire_match_count']} |")
    lines.extend([
        "", "Counts report mapped matches within configured distances. A zero count is not evidence that the real-world feature is absent.",
        "", "## Limitations and integration", "",
        "- The organizer thermal source is a simulated/demo dataset. This engine is rule-based and does not establish real incidents.",
        "- OSM tags are community-mapped; industrial land-use is not proof of an operating facility or heat source, and agricultural land-use is not proof of burning.",
        "- The processed Geofabrik layers have geographic gaps and are not an authoritative national inventory. Positive matches are traceable; negative spatial results remain unknown.",
        "- EONET-like records are curated/simulated. They must not be described as live or independent.",
        "- Phase 5 may define calibrated ranking/decision logic only after review; this Phase 4 output contains statuses and evidence, not scores or priorities.",
        "- P02/P03 integration should consume event IDs and evidence references without treating any status as a confirmed incident.",
        "", "## Generated outputs", "",
        "- `event_hypothesis_assessments.csv` — one row for every event/hypothesis pair.",
        "- `hypothesis_evidence_traceability.csv` — rule-level findings and source detection/row/context references.",
        "- `event_context_summary.csv` — temporal, FRP, quality, duplicate, footprint, and nearby-context measures.",
        "- `unassigned_noise_observations.csv` — all DBSCAN noise retained without an invented event link.",
        "- `phase4_investigation_rules.json` and `phase4_input_integrity.json`.",
        "- `phase4_hypothesis_matrix.svg` and `phase4_evidence_counts.svg`.",
        "- `PHASE4_HYPOTHESIS_INVESTIGATION_REPORT.md`.",
    ])
    return "\n".join(lines) + "\n"


def validate_outputs(output: Path, event_count: int, noise_count: int) -> None:
    import xml.etree.ElementTree as ET
    required_csv = {
        "event_hypothesis_assessments.csv": event_count * 4,
        "hypothesis_evidence_traceability.csv": None,
        "event_context_summary.csv": event_count,
        "unassigned_noise_observations.csv": noise_count,
    }
    for name, expected in required_csv.items():
        path = output / name
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle); rows = list(reader)
            if not reader.fieldnames or any(not f for f in reader.fieldnames):
                raise RuntimeError(f"Invalid CSV header: {name}")
        if path.stat().st_size == 0 or (expected is not None and len(rows) != expected):
            raise RuntimeError(f"Invalid generated CSV: {name}; rows={len(rows)} expected={expected}")
    assessments = _rows(output / "event_hypothesis_assessments.csv")
    counts = Counter(r["event_id"] for r in assessments)
    if len(counts) != event_count or any(v != 4 for v in counts.values()):
        raise RuntimeError("Not every Phase 3 event has all four hypothesis assessments")
    for row in assessments:
        if row["hypothesis_id"] not in HYPOTHESES:
            raise RuntimeError("Unknown hypothesis in assessment output")
        if row["status"] not in ("SUPPORTED_BY_EVIDENCE", "WEAK_EVIDENCE", "CONTRADICTED_BY_EVIDENCE", "INSUFFICIENT_EVIDENCE"):
            raise RuntimeError("Unknown status in assessment output")
        for key in ("supporting_evidence_json", "contradicting_evidence_json", "missing_evidence_json"):
            json.loads(row[key])
    for name in ("phase4_investigation_rules.json", "phase4_input_integrity.json"):
        data = json.loads((output / name).read_text(encoding="utf-8"))
        if not data:
            raise RuntimeError(f"Generated JSON is empty: {name}")
    for name in ("phase4_hypothesis_matrix.svg", "phase4_evidence_counts.svg"):
        root = ET.parse(output / name).getroot()
        if not root.tag.endswith("svg") or not list(root):
            raise RuntimeError(f"Invalid visualization: {name}")
    if (output / "PHASE4_HYPOTHESIS_INVESTIGATION_REPORT.md").stat().st_size < 500:
        raise RuntimeError("Phase 4 report unexpectedly short or empty")


if __name__ == "__main__":
    raise SystemExit(main())
