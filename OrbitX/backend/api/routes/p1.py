import json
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
from intelligence.fire.organizer import OrganizerFirmsValidator
from intelligence.fire.service import FirmsIngestionService

router = APIRouter()
ROOT = Path(__file__).resolve().parents[3]
DATA_ROOT = ROOT / "data" / "02_PROCESSED_DATA"
P01_OUTPUTS = ROOT / "data" / "03_MODULE_DATA" / "P01_FIREFINGERPRINT" / "experiments"
FIRMS_CSV = DATA_ROOT / "ORGANIZER" / "TRACK2_EARTHWATCH" / "firms_thermal_detections_normalized.csv"

_LAST_RUN: dict[str, Any] | None = None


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


@router.post("/run")
def run_pipeline(limit: int = Query(1500, ge=100, le=5000), eps_km: float = Query(5.0, ge=0.5, le=50.0), min_samples: int = Query(3, ge=2, le=20), window_hours: int = Query(24, ge=1, le=72)):
    """Run canonical P01 clustering on processed FIRMS data (on-demand)."""
    global _LAST_RUN
    if not FIRMS_CSV.exists():
        return {"status": "no_data", "message": "Processed FIRMS CSV not found.", "path": str(FIRMS_CSV)}

    df = pd.read_csv(FIRMS_CSV, nrows=limit)
    validator = OrganizerFirmsValidator()
    validated = validator.validate_frame(df, name="processed_firms", expected_is_valid=True)
    canonical, duplicate_groups, observation_counts = prepare_canonical_observations(validated)

    configs = build_experiment_configs(eps_km_values=[eps_km], min_samples_values=[min_samples], temporal_window_hours_values=[window_hours])
    result = run_sensitivity_experiment(canonical, configs=configs)

    clusters = result.get("cluster_summaries", []) if isinstance(result, dict) else []
    config_summaries = result.get("config_summaries", []) if isinstance(result, dict) else []

    incidents = []
    for c in clusters[:200]:
        incidents.append({
            "incident_id": c.get("cluster_id") or c.get("event_id") or f"CL-{len(incidents)+1}",
            "window_id": c.get("window_id"),
            "observation_count": c.get("observation_count"),
            "centroid_latitude": c.get("centroid_latitude"),
            "centroid_longitude": c.get("centroid_longitude"),
            "start_time_utc": c.get("window_start_utc") or c.get("first_observation_utc"),
            "end_time_utc": c.get("window_end_utc") or c.get("last_observation_utc"),
            "mean_frp_mw": c.get("positive_frp_mean") or c.get("frp_mean_mw"),
            "max_frp_mw": c.get("positive_frp_max"),
            "confidence_summary": c.get("dominant_confidence_class") or c.get("confidence_summary"),
            "status": "candidate_cluster",
            "explanation": "DBSCAN cluster from canonical P01 clustering (processed FIRMS). Not confirmed fire.",
        })

    payload = _json_safe({
        "status": "ok",
        "module": "P1 FireFingerprint",
        "canonical_code": "intelligence.fire",
        "config": {"eps_km": eps_km, "min_samples": min_samples, "window_hours": window_hours, "rows_loaded": int(len(df))},
        "observation_counts": observation_counts,
        "validation_summary": getattr(validated, "summary", None),
        "config_summaries": config_summaries,
        "incident_count": len(incidents),
        "incidents": incidents,
        "notes": [
            "On-demand canonical P01 clustering run (DBSCAN) over processed FIRMS data.",
            "Clusters are candidate thermal groupings, not confirmed wildfire incidents.",
            "Temporal/investigation/scoring full pipeline can be layered for deeper analysis.",
        ],
    })
    _LAST_RUN = payload
    return payload


@router.get("/incidents")
def incidents(limit: int = Query(200, ge=1, le=1000)):
    """Return incidents/clusters from the last on-demand P01 run."""
    if _LAST_RUN is None:
        return {
            "status": "no_run",
            "module": "P1 FireFingerprint",
            "canonical_code": "intelligence.fire",
            "message": "No P01 run yet. Call POST /api/p1/run first.",
            "items": [],
        }
    items = (_LAST_RUN.get("incidents") or [])[:limit]
    return {
        "status": "ok",
        "module": "P1 FireFingerprint",
        "canonical_code": "intelligence.fire",
        "count": len(items),
        "total": _LAST_RUN.get("incident_count", len(items)),
        "config": _LAST_RUN.get("config"),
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
