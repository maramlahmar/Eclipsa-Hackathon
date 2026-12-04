"""Run Phase 3 temporal association from immutable Phase 2 DBSCAN outputs."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path
from xml.sax.saxutils import escape

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from intelligence.fire.temporal import TemporalConfig, associate_clusters  # noqa: E402

EXPERIMENT_DIR = ROOT / "data/03_MODULE_DATA/P01_FIREFINGERPRINT/experiments/DBSCAN_SENSITIVITY"
DEFAULT_OUTPUT = ROOT / "data/03_MODULE_DATA/P01_FIREFINGERPRINT/experiments/PHASE3_TEMPORAL_PERSISTENCE"


def write_csv(path: Path, rows: list[dict], columns: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if columns is None:
        columns = list(dict.fromkeys(k for row in rows for k in row))
    if not columns:
        raise ValueError(f"CSV schema is required even when there are no records: {path}")
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore", lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, path)
    except BaseException:
        try:
            os.unlink(temp_name)
        except FileNotFoundError:
            pass
        raise


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, path)
    except BaseException:
        try:
            os.unlink(temp_name)
        except FileNotFoundError:
            pass
        raise


def _safe_filename(value: str) -> str:
    return "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in value)


def render_timeline(nodes: list[dict], edges: list[dict], noise: list[dict], path: Path) -> None:
    # Compact dependency-free SVG: UTC time horizontally, latitude vertically.
    if not nodes:
        write_text(path, '<svg xmlns="http://www.w3.org/2000/svg" width="900" height="240"><text x="20" y="40">No DBSCAN cluster nodes</text></svg>')
        return
    times = [pd.to_datetime(n["first_observation_utc"], utc=True).timestamp() for n in nodes]
    lats = [float(n["centroid_latitude"]) for n in nodes]
    t0, t1 = min(times), max(times)
    y0, y1 = min(lats), max(lats)
    width, height, pad = 1200, 620, 70
    def xy(node: dict) -> tuple[float, float]:
        t = pd.to_datetime(node["first_observation_utc"], utc=True).timestamp()
        lat = float(node["centroid_latitude"])
        x = pad + (0.5 if t1 == t0 else (t - t0) / (t1 - t0)) * (width - 2 * pad)
        y = height - pad - (0.5 if y1 == y0 else (lat - y0) / (y1 - y0)) * (height - 2 * pad)
        return x, y
    by_cluster = {str(n["cluster_id"]): n for n in nodes}
    colors: dict[str, str] = {}
    palette = ["#176b87", "#c45124", "#567d46", "#8756a1", "#b18016", "#2f7b72", "#a33f66"]
    for i, event in enumerate(sorted({str(n["event_id"]) for n in nodes})):
        colors[event] = palette[i % len(palette)]
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
             '<rect width="100%" height="100%" fill="#fbfcfe"/>',
             '<text x="70" y="30" font-family="sans-serif" font-size="19" font-weight="bold">P01 temporal cluster association</text>',
             f'<path d="M{pad} {height-pad} H{width-pad} M{pad} {pad} V{height-pad}" stroke="#556" fill="none"/>',
             f'<text x="{width/2}" y="{height-15}" text-anchor="middle" font-family="sans-serif" font-size="13">Observation time (UTC)</text>',
             f'<text x="18" y="{height/2}" transform="rotate(-90 18 {height/2})" text-anchor="middle" font-family="sans-serif" font-size="13">Centroid latitude</text>']
    for edge in edges:
        left, right = by_cluster.get(str(edge["from_cluster_id"])), by_cluster.get(str(edge["to_cluster_id"]))
        if left is None or right is None:
            continue
        x1, y1p = xy(left); x2, y2p = xy(right)
        dash = "" if edge["association_type"] == "confirmed_observation_continuity" else ' stroke-dasharray="7 5"'
        parts.append(f'<line x1="{x1:.1f}" y1="{y1p:.1f}" x2="{x2:.1f}" y2="{y2p:.1f}" stroke="{colors[left["event_id"]]}" stroke-width="2" opacity="0.65"{dash}/>')
    for node in nodes:
        x, y = xy(node)
        parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{colors[node["event_id"]]}" stroke="white" stroke-width="1.5"><title>{escape(str(node["event_id"]))} | {escape(str(node["cluster_id"]))}</title></circle>')
    parts.append(f'<text x="{pad}" y="{height-42}" font-family="sans-serif" font-size="11">Noise observations retained: {len(noise)}</text>')
    parts.append('<text x="70" y="55" font-family="sans-serif" font-size="11">Solid: confirmed observation continuity under strict thresholds; dashed: uncertain association. Neither confirms wildfire.</text>')
    parts.append('</svg>')
    write_text(path, "\n".join(parts))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config-id", default="eps5km_ms3_win6h", help="Existing DBSCAN configuration ID")
    parser.add_argument("--assignments", type=Path, default=EXPERIMENT_DIR / "dbscan_assignments.csv")
    parser.add_argument("--cluster-summary", type=Path, default=EXPERIMENT_DIR / "dbscan_cluster_summary.csv")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--overwrite", action="store_true", help="Replace only files generated by this Phase 3 runner")
    parser.add_argument("--max-association-gap-hours", type=float, default=48)
    parser.add_argument("--max-centroid-distance-km", type=float, default=15)
    parser.add_argument("--max-footprint-gap-km", type=float, default=8)
    parser.add_argument("--confirmed-max-observation-gap-hours", type=float, default=12)
    parser.add_argument("--expansion-tolerance-km2", type=float, default=1)
    args = parser.parse_args()
    if args.output_dir.exists() and any(args.output_dir.iterdir()) and not args.overwrite:
        parser.error(f"Refusing to overwrite non-empty output directory: {args.output_dir}")
    if not args.assignments.is_file() or not args.cluster_summary.is_file():
        parser.error("Existing Phase 2 assignments and cluster summary are required")
    cfg = TemporalConfig(args.max_association_gap_hours, args.max_centroid_distance_km,
                         args.max_footprint_gap_km, args.confirmed_max_observation_gap_hours,
                         args.expansion_tolerance_km2)
    args.output_dir.mkdir(parents=True, exist_ok=True)

    clusters = pd.read_csv(args.cluster_summary, dtype=str)
    clusters = clusters[clusters["config_id"] == args.config_id].fillna("")
    if clusters.empty:
        parser.error(f"No cluster-summary rows for config {args.config_id!r}")
    source_cols = None
    members: list[dict] = []
    noise: list[dict] = []
    excluded: list[dict] = []
    windows: dict[str, dict] = {}
    for chunk in pd.read_csv(args.assignments, dtype=str, chunksize=50000, keep_default_na=False):
        if source_cols is None:
            source_cols = list(chunk.columns)
        selected = chunk[chunk["config_id"] == args.config_id]
        for row in selected.to_dict("records"):
            wid = row.get("window_id", "")
            if wid:
                win = windows.setdefault(wid, {"window_id": wid, "window_start_utc": row.get("window_start_utc", ""), "window_end_utc": row.get("window_end_utc", ""), "canonical_observation_count": 0, "noise_observation_count": 0, "excluded_observation_count": 0})
                if row.get("is_excluded", "").lower() == "true":
                    win["excluded_observation_count"] += 1
                else:
                    win["canonical_observation_count"] += 1
            if row.get("is_excluded", "").lower() == "true":
                excluded.append(row)
            elif row.get("is_noise", "").lower() == "true" or row.get("dbscan_label") == "-1":
                noise.append(row)
                if wid in windows:
                    windows[wid]["noise_observation_count"] += 1
            else:
                members.append(row)

    node_rows = clusters.to_dict("records")
    node_rows, edges, events = associate_clusters(node_rows, cfg)
    event_for_cluster = {str(n["cluster_id"]): n["event_id"] for n in node_rows}
    investigation_by_cluster = Counter()
    for row in members:
        if row.get("validation_status") == "investigation_required":
            investigation_by_cluster[row.get("cluster_id", "")] += 1
    for node in node_rows:
        cid = str(node["cluster_id"])
        node["investigation_required_count_from_assignments"] = investigation_by_cluster[cid]
        node["activity_interpretation"] = "thermal observations; not confirmed wildfire activity"

    # Preserve full member-level source and duplicate traceability.
    for row in members:
        row["event_id"] = event_for_cluster.get(row.get("cluster_id", ""), "")
        row["event_interpretation"] = "associated thermal observations; not confirmed wildfire activity"
    for row in noise:
        row["event_id"] = ""
        row["temporal_interpretation"] = "DBSCAN noise retained; no cluster association inferred"
    for row in excluded:
        row["event_id"] = ""
        row["temporal_interpretation"] = "excluded by existing DBSCAN eligibility rules; retained without temporal event assignment"

    # Mark genuine empty UTC bins between the first and last represented bins.
    by_start = sorted(windows.values(), key=lambda r: r["window_start_utc"])
    if by_start:
        step_hours = int(float(clusters.iloc[0]["temporal_window_hours"]))
        cursor = pd.to_datetime(by_start[0]["window_start_utc"], utc=True)
        last = pd.to_datetime(by_start[-1]["window_start_utc"], utc=True)
        while cursor < last:
            key = cursor.strftime("%Y-%m-%dT%H:%M:%SZ")
            wid = "window_" + cursor.strftime("%Y%m%dT%H%M%SZ")
            if not any(v["window_start_utc"] == key for v in windows.values()):
                windows[wid] = {"window_id": wid, "window_start_utc": key,
                                "window_end_utc": (cursor + pd.Timedelta(hours=step_hours)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                                "canonical_observation_count": 0, "noise_observation_count": 0,
                                "excluded_observation_count": 0, "observation_gap": True}
            cursor += pd.Timedelta(hours=step_hours)
    for win in windows.values():
        win.setdefault("observation_gap", win["canonical_observation_count"] == 0)

    # Event-window rows are explicit, one row per event and DBSCAN window.
    event_windows = []
    by_event: dict[str, list[dict]] = defaultdict(list)
    for node in node_rows:
        by_event[node["event_id"]].append(node)
    for event_id, rows in by_event.items():
        rows.sort(key=lambda r: r["first_observation_utc"])
        previous_area = None
        for node in rows:
            area = float(node["approximate_footprint_area_km2"])
            delta = None if previous_area is None else area - previous_area
            tolerance = cfg.expansion_tolerance_km2
            trend = "initial" if delta is None else "expansion" if delta > tolerance else "contraction" if delta < -tolerance else "stable"
            event_windows.append({"event_id": event_id, "window_id": node["window_id"], "window_start_utc": node["window_start_utc"], "window_end_utc": node["window_end_utc"], "cluster_id": node["cluster_id"], "observation_count": node["observation_count"], "approximate_footprint_area_km2": area, "area_change_km2": "" if delta is None else round(delta, 6), "footprint_trend": trend, "investigation_required_count": node["investigation_required_count"]})
            previous_area = area

    names = {
        "temporal_cluster_nodes.csv": node_rows,
        "temporal_associations.csv": edges,
        "temporal_event_summaries.csv": events,
        "temporal_event_windows.csv": event_windows,
        "temporal_observation_membership.csv": members,
        "temporal_noise_observations.csv": noise,
        "temporal_excluded_observations.csv": excluded,
        "temporal_window_summaries.csv": sorted(windows.values(), key=lambda r: r["window_start_utc"]),
    }
    empty_schemas = {
        "temporal_excluded_observations.csv": list(source_cols or []) + ["event_id", "temporal_interpretation"],
    }
    for name, rows in names.items():
        write_csv(args.output_dir / name, rows, empty_schemas.get(name))
    protected = {
        "normalized_csv": ROOT / "data/02_PROCESSED_DATA/ORGANIZER/TRACK2_EARTHWATCH/firms_thermal_detections_normalized.csv",
        "dbscan_assignments": args.assignments,
        "dbscan_cluster_summary": args.cluster_summary,
        "dbscan_experiment_metadata": EXPERIMENT_DIR / "dbscan_experiment_metadata.json",
        "phase1_organizer": ROOT / "intelligence/fire/organizer.py",
        "phase2_clustering": ROOT / "intelligence/fire/clustering.py",
    }
    closeout_path = EXPERIMENT_DIR / "QA_VISUALIZATIONS/original_artifact_hashes_closeout.json"
    baseline = json.loads(closeout_path.read_text(encoding="utf-8"))["sha256"]
    digests = {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in protected.items()}
    baseline_keys = {
        "normalized_csv": "data\\02_PROCESSED_DATA\\ORGANIZER\\TRACK2_EARTHWATCH\\firms_thermal_detections_normalized.csv",
        "dbscan_assignments": "data\\03_MODULE_DATA\\P01_FIREFINGERPRINT\\experiments\\DBSCAN_SENSITIVITY\\dbscan_assignments.csv",
        "dbscan_cluster_summary": "data\\03_MODULE_DATA\\P01_FIREFINGERPRINT\\experiments\\DBSCAN_SENSITIVITY\\dbscan_cluster_summary.csv",
        "dbscan_experiment_metadata": "data\\03_MODULE_DATA\\P01_FIREFINGERPRINT\\experiments\\DBSCAN_SENSITIVITY\\dbscan_experiment_metadata.json",
        "phase1_organizer": "intelligence\\fire\\organizer.py",
        "phase2_clustering": "intelligence\\fire\\clustering.py",
    }
    matches = {name: digests[name] == baseline.get(baseline_key) for name, baseline_key in baseline_keys.items()}
    integrity = {"sha256": digests, "matches_phase2_closeout_baseline": matches, "all_protected_inputs_unchanged": all(matches.values())}
    write_text(args.output_dir / "phase3_input_integrity.json", json.dumps(integrity, indent=2) + "\n")
    settings = {"config_id": args.config_id, **cfg.__dict__} if hasattr(cfg, "__dict__") else {"config_id": args.config_id, **{f: getattr(cfg, f) for f in cfg.__dataclass_fields__}}
    write_text(args.output_dir / "temporal_persistence_config.json", json.dumps(settings, indent=2) + "\n")
    render_timeline(node_rows, edges, noise, args.output_dir / "temporal_persistence_timeline.svg")
    confirmed = sum(e["association_type"] == "confirmed_observation_continuity" for e in edges)
    uncertain = len(edges) - confirmed
    split_nodes = sum(int(n["split_outdegree"]) > 1 for n in node_rows)
    merge_nodes = sum(int(n["merge_indegree"]) > 1 for n in node_rows)
    report = f"""# Phase 3 Temporal Persistence Analysis\n\n## Run summary\n\n- Existing DBSCAN configuration: `{args.config_id}` (no reclustering performed).\n- Cluster nodes: {len(node_rows)}; explicit candidate associations: {len(edges)}; event components: {len(events)}.\n- Associations: {confirmed} confirmed observation continuity, {uncertain} uncertain association.\n- Member observations with source-row/duplicate traceability: {len(members)}.\n- DBSCAN noise observations retained: {len(noise)}.\n- DBSCAN-excluded observations retained: {len(excluded)}.\n- UTC temporal bins represented: {len(windows)}; zero-observation bins marked as gaps: {sum(bool(w['observation_gap']) for w in windows.values())}.\n- Split candidate nodes observed: {split_nodes}; merge candidate nodes observed: {merge_nodes}. Detection logic is covered by synthetic tests.\n- Phase 2 normalized dataset, assignment output, cluster summary, metadata, and Phase 1/2 source files match the recorded Phase 2 close-out digests: {integrity['all_protected_inputs_unchanged']}. See `phase3_input_integrity.json`.\n\n## Method\n\nDBSCAN cluster IDs are treated as window-local references. Distinct cluster nodes are connected only between successive occupied UTC bins when the observation-time gap is within the configured maximum, centroid Haversine distance is within its limit, and estimated edge-to-edge footprint gap is within its limit. Footprint radius uses the existing cluster maximum distance from centroid. Candidate links form event components; split and merge indications come from multiple outgoing/incoming links.\n\nA link is labeled `confirmed_observation_continuity` only when the observation gap and footprint gap meet the stricter thresholds and neither cluster contains `investigation_required` observations. This wording describes observation continuity only. Other accepted links are `uncertain_association`. A missing later observation is reported as not reobserved in the available horizon; it is never interpreted as extinction.\n\nFootprint expansion/contraction compares an approximate local rectangular area from cluster bounding boxes and is descriptive only. All source detection IDs, canonical source rows, all duplicate source rows, duplicate group metadata, quality flags, and investigation status remain in the member/noise/excluded records. Noise is retained without event attribution.\n\n## Limitations\n\nAssociation thresholds are configurable and are a reviewable MVP baseline, not calibrated operational thresholds. DBSCAN summarizes observations inside fixed windows, so associations can miss within-window evolution or be sensitive to the selected Phase 2 configuration. Connected components can combine chains of uncertain links; inspect edge-level certainty before downstream use. Thermal persistence is not confirmed wildfire activity, and gaps do not establish fire extinction. Geographic area is approximate and may be distorted by longitude wrap or broad extents.\n\n## Outputs\n\n""" + "\n".join(f"- `{name}`" for name in [*names, "temporal_persistence_config.json", "phase3_input_integrity.json", "temporal_persistence_timeline.svg", "PHASE3_TEMPORAL_PERSISTENCE_REPORT.md"]) + "\n"
    write_text(args.output_dir / "PHASE3_TEMPORAL_PERSISTENCE_REPORT.md", report)
    # Fail loudly rather than leave apparently successful partial artifacts.
    import xml.etree.ElementTree as ET
    for name in names:
        target = args.output_dir / name
        with target.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.reader(handle)
            header = next(reader, None)
            if target.stat().st_size == 0 or not header or not any(cell.strip() for cell in header):
                raise RuntimeError(f"Generated CSV has no valid header: {target}")
    for name in ("phase3_input_integrity.json", "temporal_persistence_config.json"):
        json.loads((args.output_dir / name).read_text(encoding="utf-8"))
    ET.parse(args.output_dir / "temporal_persistence_timeline.svg")
    if (args.output_dir / "PHASE3_TEMPORAL_PERSISTENCE_REPORT.md").stat().st_size == 0:
        raise RuntimeError("Generated Phase 3 report is empty")
    print(json.dumps({"output_dir": str(args.output_dir), "config_id": args.config_id, "cluster_nodes": len(node_rows), "associations": len(edges), "events": len(events), "members": len(members), "noise": len(noise), "excluded": len(excluded), "windows": len(windows)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
