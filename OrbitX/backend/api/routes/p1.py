import json
import os
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from fastapi import APIRouter, Query

from intelligence.fire.clustering import (
    build_experiment_configs,
    prepare_canonical_observations,
    run_sensitivity_experiment,
)
from intelligence.fire.investigation import evaluate_event
from intelligence.fire.organizer import OrganizerFirmsValidator
from intelligence.fire.scoring import assess_hypothesis, completeness_percent, prioritize_event, score_ledger
from intelligence.fire.service import FirmsIngestionService
from intelligence.fire.temporal import associate_clusters

router = APIRouter()
ROOT = Path(__file__).resolve().parents[3]
DATA_ROOT = ROOT / "data" / "02_PROCESSED_DATA"
P01_OUTPUTS = ROOT / "data" / "03_MODULE_DATA" / "P01_FIREFINGERPRINT" / "experiments"
P01_RUNS = ROOT / "data" / "03_MODULE_DATA" / "P01_FIREFINGERPRINT" / "runs"
P01_ASSIGNMENTS = P01_RUNS / "latest_assignments.csv"
P01_INCIDENT_OBSERVATIONS = P01_RUNS / "latest_incident_observations.json"
FIRMS_CSV = DATA_ROOT / "ORGANIZER" / "TRACK2_EARTHWATCH" / "firms_thermal_detections_normalized.csv"

EONET_CURATED = ROOT / "data" / "02_PROCESSED_DATA" / "ORGANIZER" / "TRACK2_EARTHWATCH" / "eonet_curated_events_normalized.json"
_LAST_RUN: dict[str, Any] | None = None
_LAST_OBSERVATIONS: dict[str, Any] | None = None
_EONET_CACHE: list[dict[str, Any]] | None = None

def _load_eonet_curated() -> list[dict[str, Any]]:
    global _EONET_CACHE
    if _EONET_CACHE is not None:
        return _EONET_CACHE
    if not EONET_CURATED.exists():
        _EONET_CACHE = []
        return _EONET_CACHE
    try:
        data = _load_json(EONET_CURATED)
        items = data if isinstance(data, list) else data.get('events') or data.get('items') or []
        out = []
        for it in items:
            # only wildfire-category events are relevant for P1 wildfire hypothesis
            cat_ids = [str(c).lower() for c in (it.get('category_ids') or [])]
            cats = [str(c.get('id','')).lower() for c in (it.get('categories') or []) if isinstance(c, dict)]
            all_cats = set(cat_ids + cats)
            if all_cats and not any('wildfire' in c or 'fire' in c for c in all_cats):
                continue
            lat = _safe_num(it.get('latitude') or it.get('lat'), None)
            lon = _safe_num(it.get('longitude') or it.get('lon'), None)
            geom = it.get('geometry')
            # geometry can be a list of points or a dict
            if (lat is None or lon is None) and isinstance(geom, list) and geom:
                g0 = geom[-1] if isinstance(geom[-1], dict) else {}
                coords = g0.get('coordinates')
                if isinstance(coords, (list,tuple)) and len(coords)>=2 and isinstance(coords[0], (int,float)):
                    lon = _safe_num(coords[0], lon); lat = _safe_num(coords[1], lat)
            if (lat is None or lon is None) and isinstance(geom, dict):
                coords = geom.get('coordinates')
                if isinstance(coords, (list,tuple)) and len(coords)>=2 and isinstance(coords[0], (int,float)):
                    lon = _safe_num(coords[0], lon); lat = _safe_num(coords[1], lat)
            if lat is None or lon is None:
                continue
            out.append({'event_id': it.get('event_id') or it.get('id') or '', 'title': it.get('title') or it.get('name') or '', 'latitude': lat, 'longitude': lon, 'date': it.get('date') or it.get('closed') or it.get('updated') or ''})
        _EONET_CACHE = out
    except Exception:
        _EONET_CACHE = []
    return _EONET_CACHE

def _haversine_km(lat1, lon1, lat2, lon2):
    import math
    R=6371.0088
    p1,p2=math.radians(lat1),math.radians(lat2)
    dphi=math.radians(lat2-lat1); dl=math.radians(lon2-lon1)
    a=math.sin(dphi/2)**2+math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return 2*R*math.asin(math.sqrt(a))

def _eonet_matches_for(lat, lon, max_km=50.0):
    if lat is None or lon is None: return []
    matches=[]
    for ev in _load_eonet_curated():
        d=_haversine_km(lat,lon,ev['latitude'],ev['longitude'])
        if d<=max_km:
            matches.append({'event_id':ev['event_id'],'title':ev['title'],'distance_km':round(d,3),'cluster_id':'','category':'wildfires'})
    matches.sort(key=lambda x:x['distance_km'])
    return matches[:5]

GPKG_PATH = ROOT / "data" / "02_PROCESSED_DATA" / "GEOSPATIAL" / "GEOFABRIK" / "vigifeu_geofabrik_sample.gpkg"
_OSM_CONTEXT_CACHE: list[dict[str, Any]] | None = None

def _gpkg_to_wkb(blob: bytes) -> bytes:
    if not blob or blob[:2] != b'GP':
        return blob
    flags = blob[3]
    envelope_indicator = (flags >> 1) & 0x07
    envelope_sizes = {0:0,1:32,2:48,3:48,4:64}
    header_len = 8 + envelope_sizes.get(envelope_indicator, 0)
    return blob[header_len:]

def _load_osm_context() -> list[dict[str, Any]]:
    global _OSM_CONTEXT_CACHE
    if _OSM_CONTEXT_CACHE is not None:
        return _OSM_CONTEXT_CACHE
    if not GPKG_PATH.exists():
        _OSM_CONTEXT_CACHE = []
        return _OSM_CONTEXT_CACHE
    try:
        import sqlite3
        from shapely import wkb
        out: list[dict[str, Any]] = []
        con = sqlite3.connect(str(GPKG_PATH))
        cur = con.cursor()
        # forests / vegetation -> H1
        try:
            cur.execute("SELECT geom, osm_id, name, landuse, natural, leisure FROM forests_vegetation")
            for geom_blob, osm_id, name, landuse, natural, leisure in cur.fetchall():
                try:
                    g = wkb.loads(_gpkg_to_wkb(geom_blob))
                    c = g.centroid
                    cat = natural or landuse or leisure or 'vegetation'
                    out.append({'layer':'forests','category':str(cat),'osm_id':str(osm_id or ''),'name':str(name or ''),'lat':float(c.y),'lon':float(c.x)})
                except Exception:
                    continue
        except Exception:
            pass
        # landuse context -> H2/H3
        try:
            cur.execute("SELECT geom, osm_id, name, landuse, fclass FROM landuse_context")
            for geom_blob, osm_id, name, landuse, fclass in cur.fetchall():
                try:
                    g = wkb.loads(_gpkg_to_wkb(geom_blob))
                    c = g.centroid
                    cat = str(landuse or fclass or 'landuse')
                    out.append({'layer':'landuse','category':cat,'osm_id':str(osm_id or ''),'name':str(name or ''),'lat':float(c.y),'lon':float(c.x)})
                except Exception:
                    continue
        except Exception:
            pass
        con.close()
        _OSM_CONTEXT_CACHE = out
    except Exception:
        _OSM_CONTEXT_CACHE = []
    return _OSM_CONTEXT_CACHE

def _contextual_matches_for(lat, lon, max_km=5.0):
    if lat is None or lon is None:
        return []
    matches=[]
    for f in _load_osm_context():
        d=_haversine_km(lat,lon,f['lat'],f['lon'])
        if d>max_km:
            continue
        layer = f['layer']
        cat = str(f.get('category') or '')
        # only emit categories that investigation rules recognize
        if layer == 'forests':
            matches.append({'layer':'forests','category':cat,'osm_id':f['osm_id'],'name':f['name'],'distance_km':round(d,3),'cluster_id':''})
        elif layer == 'landuse':
            if cat in {'farmland','orchard','vineyard','farmyard','allotments','industrial'}:
                matches.append({'layer':'landuse','category':cat,'osm_id':f['osm_id'],'name':f['name'],'distance_km':round(d,3),'cluster_id':''})
            # residential/commercial/military etc are contextual but not directly used by H1-H3 rules; skip to avoid noise
    matches.sort(key=lambda x:x['distance_km'])
    # keep a few per relevant type
    return matches[:10]


def _load_json(path: Path):
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _json_safe(obj: Any):
    if isinstance(obj, dict):
        return {str(k): _json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple, set)):
        return [_json_safe(v) for v in obj]
    if isinstance(obj, np.generic):
        return obj.item()
    if isinstance(obj, Path):
        return str(obj)
    if isinstance(obj, pd.Timestamp):
        return obj.isoformat()
    if hasattr(obj, "to_dict") and not isinstance(obj, type):
        try:
            return _json_safe(obj.to_dict())
        except Exception:
            pass
    return obj

def _atomic_write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _bbox_area_km2(bbox: dict[str, float]) -> float:
    lat0 = (bbox["min_latitude"] + bbox["max_latitude"]) / 2.0
    width = _haversine_km(lat0, bbox["min_longitude"], lat0, bbox["max_longitude"])
    height = _haversine_km(bbox["min_latitude"], 0.0, bbox["max_latitude"], 0.0)
    return max(0.0, width * height)


def _persist_run(payload: dict[str, Any], incident_observations: dict[str, Any] | None = None) -> dict[str, str]:
    P01_RUNS.mkdir(parents=True, exist_ok=True)
    from datetime import datetime, timezone
    ts = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    latest = P01_RUNS / 'latest_run.json'
    stamped = P01_RUNS / f'run_{ts}.json'
    incidents = P01_RUNS / 'latest_incidents.json'
    _atomic_write_json(stamped, payload)
    _atomic_write_json(latest, payload)
    _atomic_write_json(incidents, {
        'status': payload.get('status'),
        'module': payload.get('module'),
        'canonical_code': payload.get('canonical_code'),
        'config': payload.get('config'),
        'incident_count': payload.get('incident_count'),
        'items': payload.get('incidents', []),
        'generated_at_utc': ts,
    })
    artifacts = {'latest_run': str(latest), 'timestamped_run': str(stamped), 'latest_incidents': str(incidents)}
    if incident_observations is not None:
        _atomic_write_json(P01_INCIDENT_OBSERVATIONS, {
            'status': payload.get('status'),
            'module': payload.get('module'),
            'canonical_code': payload.get('canonical_code'),
            'config': payload.get('config'),
            'generated_at_utc': ts,
            'source': 'P01 DBSCAN assignments -> temporal event association',
            'incident_count': payload.get('incident_count'),
            'items': incident_observations,
        })
        artifacts['latest_incident_observations'] = str(P01_INCIDENT_OBSERVATIONS)
        artifacts['latest_assignments'] = str(P01_ASSIGNMENTS)
    return artifacts


@router.get("/status")
def status():
    """Canonical P01 ingestion/data status (intelligence.fire)."""
    svc = FirmsIngestionService()
    available = svc.available_raw_files()
    return {
        "module": "P1 FireFingerprint",
        "canonical_code": "intelligence.fire",
        "available_raw_products": {k.value: [str(p) for p in v] for k, v in available.items()},
        "processed_data_root": str(DATA_ROOT),
        "notes": [
            "P01 full pipeline: ingestion -> DBSCAN clustering -> temporal persistence -> 4-hypothesis investigation -> explainable scoring.",
            "Use /api/p1/run for on-demand clustering over processed FIRMS, /api/p1/incidents for last run results.",
        ],
    }


@router.get("/candidates")
def candidates():
    # Real processed organizer FIRMS data (prepared). P1 scoring/clustering can be layered on top.
    p = FIRMS_CSV
    mapped = []
    total = 0
    if p.exists():
        import csv
        with p.open(encoding="utf-8", newline="") as f:
            for i, row in enumerate(csv.DictReader(f)):
                total += 1
                if i < 50:
                    mapped.append({
                        "incident_id": row.get("detection_id"),
                        "latitude": float(row["latitude"]) if row.get("latitude") else None,
                        "longitude": float(row["longitude"]) if row.get("longitude") else None,
                        "acq_datetime_utc": row.get("acq_datetime_utc"),
                        "confidence_label": row.get("confidence_class") or row.get("confidence_raw"),
                        "frp_mw": float(row["frp_mw"]) if row.get("frp_mw") else None,
                        "source": row.get("satellite") or row.get("source_file"),
                        "footprint": None,
                        "explanation": "Processed organizer FIRMS detection (real data). Canonical P01 pipeline: intelligence.fire.",
                    })
    return {
        "status": "real_data",
        "module": "P1 FireFingerprint",
        "canonical_code": "intelligence.fire",
        "count": len(mapped),
        "total_available": total,
        "items": mapped,
        "limitations": ["Real normalized detections shown; use /api/p1/run for on-demand clustering/incidents."],
    }


def _safe_num(v, default=0.0):
    try:
        if v is None or v == "":
            return default
        return float(v)
    except Exception:
        return default


def _event_metrics(summary: dict[str, Any], nodes: list[dict[str, Any]]) -> dict[str, Any]:
    obs = sum(int(_safe_num(n.get("observation_count"), 0)) for n in nodes)
    inv = sum(int(_safe_num(n.get("investigation_required_count"), 0)) for n in nodes)
    unknown_conf = sum(int(_safe_num(n.get("unknown_confidence_count"), 0)) for n in nodes)
    missing_frp = sum(int(_safe_num(n.get("missing_frp_count"), 0)) for n in nodes)
    negative_frp = sum(int(_safe_num(n.get("negative_frp_count"), 0)) for n in nodes)
    positive_frp = sum(int(_safe_num(n.get("positive_frp_count"), 0)) for n in nodes)
    low_conf = sum(int(_safe_num(n.get("low_confidence_count"), 0)) for n in nodes)
    dup_conflict = sum(int(_safe_num(n.get("duplicate_payload_conflict_count"), 0)) for n in nodes)
    dup_groups = sum(int(_safe_num(n.get("duplicate_group_count"), 0)) for n in nodes)
    # footprint expansion windows: count positive area deltas
    areas = [_safe_num(n.get("approximate_footprint_area_km2"), 0.0) for n in sorted(nodes, key=lambda x: str(x.get("window_start_utc") or ""))]
    expansions = sum(1 for a, b in zip(areas, areas[1:]) if (b - a) > 1.0)
    # median frp from nodes
    frps = [float(n.get("positive_frp_median") or n.get("positive_frp_mean") or 0.0) for n in nodes if (n.get("positive_frp_median") is not None or n.get("positive_frp_mean") is not None)]
    median_frp = sorted(frps)[len(frps)//2] if frps else 0.0
    return {
        "cluster_node_count": int(_safe_num(summary.get("cluster_node_count"), len(nodes))),
        "observation_count": obs or int(_safe_num(summary.get("observation_count"), 0)),
        "investigation_required_count": inv or int(_safe_num(summary.get("investigation_required_observation_count"), 0)),
        "unknown_confidence_count": unknown_conf,
        "missing_frp_count": missing_frp,
        "negative_frp_count": negative_frp,
        "positive_frp_count": positive_frp,
        "low_confidence_count": low_conf,
        "duplicate_payload_conflict_count": dup_conflict,
        "duplicate_group_count": dup_groups,
        "footprint_expansion_windows": expansions,
        "positive_frp_median_mw": median_frp,
    }


def _full_pipeline(limit: int, eps_km: float, min_samples: int, window_hours: int) -> dict[str, Any]:
    if not FIRMS_CSV.exists():
        return {"status": "no_data", "message": "Processed FIRMS CSV not found.", "path": str(FIRMS_CSV)}

    df = pd.read_csv(FIRMS_CSV, nrows=limit)
    validator = OrganizerFirmsValidator()
    validated = validator.validate_frame(df, name="processed_firms", expected_is_valid=True)
    canonical, duplicate_groups, observation_counts = prepare_canonical_observations(validated)

    configs = build_experiment_configs(eps_km_values=[eps_km], min_samples_values=[min_samples], temporal_window_hours_values=[window_hours])
    result = run_sensitivity_experiment(canonical, configs=configs, assignments_path=P01_ASSIGNMENTS)
    clusters = result.get("cluster_summaries", []) if isinstance(result, dict) else []
    config_summaries = result.get("config_summaries", []) if isinstance(result, dict) else []

    # Temporal association (canonical module)
    try:
        nodes, edges, event_summaries = associate_clusters(clusters)
    except Exception:
        nodes, edges, event_summaries = [], [], []
        # fallback: one event per cluster
        for i, c in enumerate(clusters):
            event_summaries.append({
                "event_id": c.get("cluster_id") or f"P01-EVT-{i+1:05d}",
                "first_observation_utc": c.get("window_start_utc") or c.get("first_observation_utc"),
                "last_observation_utc": c.get("window_end_utc") or c.get("last_observation_utc"),
                "cluster_node_count": 1,
                "observation_count": c.get("observation_count", 0),
            })
            nodes.append(dict(c, event_id=event_summaries[-1]["event_id"]))

    nodes_by_event: dict[str, list[dict[str, Any]]] = {}
    for n in nodes:
        nodes_by_event.setdefault(str(n.get("event_id")), []).append(n)

    # Real DBSCAN assignment membership, associated to temporal events through node cluster IDs.
    # This is read back from the canonical experiment output; no second clustering is performed here.
    cluster_to_event = {
        str(n.get("cluster_id")): str(n.get("event_id"))
        for n in nodes
        if n.get("cluster_id")
    }
    observations_by_event: dict[str, list[dict[str, Any]]] = {}
    if P01_ASSIGNMENTS.exists():
        try:
            assignments = pd.read_csv(P01_ASSIGNMENTS, keep_default_na=False, dtype=str)
            for row in assignments.to_dict(orient="records"):
                cluster_id = str(row.get("cluster_id") or "").strip()
                if not cluster_id:
                    continue
                if str(row.get("is_noise") or "").strip().lower() in {"true", "1"}:
                    continue
                if str(row.get("is_excluded") or "").strip().lower() in {"true", "1"}:
                    continue
                event_id = cluster_to_event.get(cluster_id)
                if not event_id:
                    continue
                observations_by_event.setdefault(event_id, []).append({
                    "detection_id": str(row.get("detection_id") or ""),
                    "latitude": _safe_num(row.get("latitude"), None),
                    "longitude": _safe_num(row.get("longitude"), None),
                    "acq_datetime_utc": str(row.get("acq_datetime_utc") or ""),
                    "frp_mw": _safe_num(row.get("frp_mw"), None),
                    "confidence_raw": str(row.get("confidence_raw") or ""),
                    "confidence_class": str(row.get("confidence_class") or ""),
                    "satellite": str(row.get("satellite") or ""),
                    "daynight": str(row.get("daynight") or ""),
                    "source_file": str(row.get("source_file") or ""),
                    "source_row_number": str(row.get("source_row_number") or ""),
                    "cluster_id": cluster_id,
                    "window_id": str(row.get("window_id") or ""),
                })
        except Exception:
            observations_by_event = {}
    for event_items in observations_by_event.values():
        event_items.sort(key=lambda item: str(item.get("acq_datetime_utc") or ""))

    incidents: list[dict[str, Any]] = []
    for summary in event_summaries:
        event_id = str(summary.get("event_id"))
        ev_nodes = nodes_by_event.get(event_id, [])
        metrics = _event_metrics(summary, ev_nodes)
        trace = {
            "event": (event_id,),
            "rows": tuple(),
            "clusters": tuple(str(n.get("cluster_id", "")) for n in ev_nodes),
            "positive_frp": tuple(),
            "positive_frp_rows": tuple(),
        }
        # representative location (needed for context matching)
        lat = None
        lon = None
        if ev_nodes:
            lats = [_safe_num(n.get("centroid_latitude"), None) for n in ev_nodes]
            lons = [_safe_num(n.get("centroid_longitude"), None) for n in ev_nodes]
            lats = [x for x in lats if x is not None]
            lons = [x for x in lons if x is not None]
            if lats and lons:
                lat = sum(lats)/len(lats)
                lon = sum(lons)/len(lons)

        eonet_matches = _eonet_matches_for(lat, lon, max_km=50.0)
        contextual_matches = _contextual_matches_for(lat, lon, max_km=5.0)
        assessments = evaluate_event(event_id=event_id, metrics=metrics, contextual_matches=contextual_matches, eonet_matches=eonet_matches, trace=trace)
        # Build evidence rows for scoring
        evidence_rows: list[dict[str, Any]] = []
        for a in assessments:
            for pol, items in [("supporting", a.supporting_evidence), ("contradicting", a.contradicting_evidence), ("missing", a.missing_evidence)]:
                for ev in items:
                    evidence_rows.append({
                        "event_id": event_id,
                        "hypothesis_id": a.hypothesis_id,
                        "polarity": ev.polarity,
                        "rule_id": ev.rule_id,
                        "description": ev.description,
                        "source": ev.source,
                        "evidence_id": ev.evidence_id,
                        "strength": ev.strength,
                    })
        scored = score_ledger(evidence_rows)
        thermal_fraction = 1.0 if metrics.get("positive_frp_count", 0) > 0 else 0.0
        temporal_fraction = min(1.0, max(0.0, metrics.get("cluster_node_count", 0) / 3.0))
        comp = completeness_percent(
            thermal_fraction=thermal_fraction,
            temporal_fraction=temporal_fraction,
            quality_available=True,
            hypothesis_context_available=bool(eonet_matches) or bool(contextual_matches),
            independent_validation_available=False,
        )
        hypothesis_scores = [assess_hypothesis(event_id, h, scored, comp) for h in ["H1_WILDFIRE","H2_AGRICULTURAL_BURNING","H3_INDUSTRIAL_HEAT","H4_ISOLATED_ANOMALY"]]
        missing_specific = sum(1 for r in scored if r.get("polarity") == "missing" and str(r.get("rule_id","")).startswith("MISSING-MAPPED-"))
        uncertain_association = sum(1 for n in ev_nodes if str(n.get("event_node_role")) == "associated_activity")
        priority = prioritize_event(metrics, hypothesis_scores, missing_specific_context_count=missing_specific, uncertain_association_count=uncertain_association, completeness_percent_value=comp)

        # Actual cluster-node bounding box, not an invented radius or a verified perimeter.
        bbox_values = [
            n for n in ev_nodes
            if all(n.get(k) is not None and n.get(k) != "" for k in (
                "bbox_min_latitude", "bbox_min_longitude", "bbox_max_latitude", "bbox_max_longitude"
            ))
        ]
        bbox = None
        estimated_area_km2 = None
        if bbox_values:
            bbox = {
                "min_latitude": _safe_num(min(n["bbox_min_latitude"] for n in bbox_values), None),
                "min_longitude": _safe_num(min(n["bbox_min_longitude"] for n in bbox_values), None),
                "max_latitude": _safe_num(max(n["bbox_max_latitude"] for n in bbox_values), None),
                "max_longitude": _safe_num(max(n["bbox_max_longitude"] for n in bbox_values), None),
            }
            if all(bbox[k] is not None for k in bbox):
                estimated_area_km2 = round(_bbox_area_km2(bbox), 6)
        event_observations = observations_by_event.get(event_id, [])

        incidents.append({
            "incident_id": event_id,
            "status": "candidate_incident",
            "latitude": lat,
            "longitude": lon,
            "start_time_utc": summary.get("first_observation_utc"),
            "end_time_utc": summary.get("last_observation_utc"),
            "observation_count": metrics.get("observation_count"),
            "observations_available": len(event_observations),
            "cluster_node_count": metrics.get("cluster_node_count"),
            "positive_frp_median_mw": metrics.get("positive_frp_median_mw"),
            "bbox": bbox,
            "estimated_area_km2": estimated_area_km2,
            "geometry_note": "Bounding box of associated P01 DBSCAN cluster nodes; estimated extent, not a verified fire perimeter.",
            "priority": priority,
            "hypotheses": hypothesis_scores,
            "evidence_count": len(scored),
            "metrics": metrics,
            "explanation": "Canonical P01 on-demand pipeline: DBSCAN clustering -> temporal association -> 4-hypothesis investigation -> explainable scoring. Not confirmed fire.",
        })

    # sort by priority score desc
    incidents.sort(key=lambda x: (x.get("priority", {}).get("priority_score_0_100") or -1), reverse=True)

    payload = _json_safe({
        "status": "ok",
        "module": "P1 FireFingerprint",
        "canonical_code": "intelligence.fire",
        "pipeline": ["clustering", "temporal", "investigation_4_hypotheses", "explainable_scoring"],
        "config": {"eps_km": eps_km, "min_samples": min_samples, "window_hours": window_hours, "rows_loaded": int(len(df))},
        "observation_counts": observation_counts,
        "validation_summary": getattr(validated, "summary", None),
        "config_summaries": config_summaries,
        "cluster_count": len(clusters),
        "event_count": len(event_summaries),
        "incident_count": len(incidents),
        "incidents": incidents[:200],
        "notes": [
            "On-demand canonical P01 full pipeline over processed FIRMS data.",
            "Temporal association, 4-hypothesis investigation, and explainable scoring are computed.",
            "No mapped context/EONET context is attached in this quick run; missing context is reported as unknown, not absent.",
            "Outputs are candidate incidents, not confirmed wildfire incidents.",
        ],
    })
    incident_observations = {}
    for incident in incidents[:200]:
        event_id = str(incident.get("incident_id"))
        event_items = observations_by_event.get(event_id, [])
        incident_observations[event_id] = {
            "observation_count": len(event_items),
            "first_observation_utc": incident.get("start_time_utc"),
            "last_observation_utc": incident.get("end_time_utc"),
            "items": event_items,
        }
    payload["_incident_observations"] = incident_observations
    return payload


@router.post("/run")
def run_pipeline(limit: int = Query(1500, ge=100, le=5000), eps_km: float = Query(5.0, ge=0.5, le=50.0), min_samples: int = Query(3, ge=2, le=20), window_hours: int = Query(24, ge=1, le=72)):
    """Run canonical P01 full pipeline on processed FIRMS data (on-demand)."""
    global _LAST_RUN, _LAST_OBSERVATIONS
    payload = _full_pipeline(limit=limit, eps_km=eps_km, min_samples=min_samples, window_hours=window_hours)
    if payload.get("status") == "ok":
        incident_observations = payload.pop("_incident_observations", {})
        try:
            payload["artifacts"] = _persist_run(payload, incident_observations)
        except Exception as e:
            payload["artifacts_error"] = str(e)
        _LAST_RUN = payload
        _LAST_OBSERVATIONS = incident_observations
    return payload


@router.get("/latest")
def latest_run():
    """Return latest persisted P01 run (stable incident contract)."""
    p = P01_RUNS / 'latest_run.json'
    if p.exists():
        data = _load_json(p)
        if isinstance(data, dict):
            return data
    if _LAST_RUN is not None:
        return _LAST_RUN
    return {"status": "no_run", "module": "P1 FireFingerprint", "message": "No P01 run found. Call POST /api/p1/run first."}


@router.get("/incidents")
def incidents(limit: int = Query(200, ge=1, le=1000)):
    """Return incidents from the last (or latest persisted) P01 run."""
    run = _LAST_RUN
    if run is None:
        p = P01_RUNS / 'latest_run.json'
        run = _load_json(p) if p.exists() else None
    if not run:
        return {
            "status": "no_run",
            "module": "P1 FireFingerprint",
            "canonical_code": "intelligence.fire",
            "message": "No P01 run yet. Call POST /api/p1/run first.",
            "items": [],
        }
    items = (run.get("incidents") or [])[:limit]
    return {
        "status": "ok",
        "module": "P1 FireFingerprint",
        "canonical_code": "intelligence.fire",
        "count": len(items),
        "total": run.get("incident_count", len(items)),
        "config": run.get("config"),
        "items": items,
    }


@router.get("/incidents/{incident_id}/observations")
def incident_observations(incident_id: str):
    """Return the real FIRMS observations assigned to one P01 incident by DBSCAN."""
    data = _LAST_OBSERVATIONS
    if data is None and P01_INCIDENT_OBSERVATIONS.exists():
        loaded = _load_json(P01_INCIDENT_OBSERVATIONS)
        if isinstance(loaded, dict):
            data = loaded.get("items") or {}
    if not isinstance(data, dict):
        return {
            "status": "no_observations",
            "incident_id": incident_id,
            "count": 0,
            "items": [],
            "message": "No persisted P01 observation membership. Run POST /api/p1/run first.",
        }
    item = data.get(incident_id)
    if not item:
        return {
            "status": "not_found",
            "incident_id": incident_id,
            "count": 0,
            "items": [],
        }
    items = item.get("items") or []
    return {
        "status": "ok",
        "incident_id": incident_id,
        "count": len(items),
        "source": "P01 DBSCAN assignments -> temporal event association",
        "first_observation_utc": item.get("first_observation_utc"),
        "last_observation_utc": item.get("last_observation_utc"),
        "items": items,
    }


@router.get("/investigation/summary")
def investigation_summary():
    """Expose real P01 experiment outputs if present (from data/03_MODULE_DATA/P01_FIREFINGERPRINT)."""
    summary_path = P01_OUTPUTS / "PHASE5_EXPLAINABLE_SCORING" / "phase5_input_integrity.json"
    rules_path = P01_OUTPUTS / "PHASE5_EXPLAINABLE_SCORING" / "phase5_scoring_rules.json"
    result = {
        "module": "P1 FireFingerprint",
        "canonical_code": "intelligence.fire",
        "has_experiment_outputs": P01_OUTPUTS.exists(),
        "available_experiments": [p.name for p in P01_OUTPUTS.iterdir()] if P01_OUTPUTS.exists() else [],
        "phase5_integrity": _load_json(summary_path),
        "phase5_rules": _load_json(rules_path),
        "notes": [
            "This exposes existing P01 explainable scoring outputs (real module artifacts).",
            "POST /api/p1/run executes canonical on-demand clustering over processed FIRMS.",
        ],
    }
    return result


def _load_csv(path: Path, limit: int = 200):
    if not path.exists():
        return []
    import csv
    with path.open(encoding="utf-8", newline="") as f:
        rows = []
        for i, row in enumerate(csv.DictReader(f)):
            if i >= limit:
                break
            rows.append(row)
        return rows


@router.get("/priorities")
def priorities(limit: int = 200):
    """Real P01 Phase 5 investigation priorities (processed output)."""
    p = P01_OUTPUTS / "PHASE5_EXPLAINABLE_SCORING" / "event_investigation_priorities.csv"
    rows = _load_csv(p, limit=limit)
    return {"status": "real_data", "module": "P1 FireFingerprint", "canonical_code": "intelligence.fire", "count": len(rows), "items": rows}


@router.get("/hypotheses")
def hypotheses(limit: int = 500):
    """Real P01 Phase 5 hypothesis scores (processed output)."""
    p = P01_OUTPUTS / "PHASE5_EXPLAINABLE_SCORING" / "event_hypothesis_scores.csv"
    rows = _load_csv(p, limit=limit)
    return {"status": "real_data", "module": "P1 FireFingerprint", "canonical_code": "intelligence.fire", "count": len(rows), "items": rows}
