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
    p = DATA_ROOT / "ORGANIZER" / "TRACK2_EARTHWATCH" / "firms_thermal_detections_normalized.csv"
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
