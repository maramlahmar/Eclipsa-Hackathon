import json
from pathlib import Path

from fastapi import APIRouter

from intelligence.fire.service import FirmsIngestionService

router = APIRouter()
ROOT = Path(__file__).resolve().parents[3]
DATA_ROOT = ROOT / "data" / "02_PROCESSED_DATA"
P01_OUTPUTS = ROOT / "data" / "03_MODULE_DATA" / "P01_FIREFINGERPRINT" / "experiments"


def _load_json(path: Path):
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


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
            "This endpoint reports canonical ingestion status; investigation outputs are exposed via /api/p1/investigation/summary and processed detections via /api/p1/candidates.",
        ],
    }


@router.get("/candidates")
def candidates():
    # Real processed organizer FIRMS data (prepared). P1 scoring/clustering can be layered on top.
    p = DATA_ROOT / "ORGANIZER" / "TRACK2_EARTHWATCH" / "firms_normalized.json"
    data = _load_json(p) or {"detections": []}
    items = (data.get("detections") or [])[:50]
    mapped = []
    for d in items:
        mapped.append({
            "incident_id": d.get("id"),
            "latitude": d.get("latitude"),
            "longitude": d.get("longitude"),
            "acq_datetime_utc": d.get("acq_datetime_utc"),
            "confidence_label": d.get("confidence_label"),
            "frp_mw": d.get("frp_mw"),
            "source": d.get("source"),
            "footprint": None,
            "explanation": "Processed organizer FIRMS detection (real data). Canonical P01 pipeline: intelligence.fire.",
        })
    return {
        "status": "real_data",
        "module": "P1 FireFingerprint",
        "canonical_code": "intelligence.fire",
        "count": len(mapped),
        "total_available": len(data.get("detections") or []),
        "items": mapped,
        "limitations": ["Real normalized detections shown; full clustering/scoring engine wiring can be added next."],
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
            "For full on-demand P01 investigation, wire intelligence.fire clustering->temporal->investigation->scoring service.",
        ],
    }
    return result
