import json
from pathlib import Path

from fastapi import APIRouter

router = APIRouter()
ROOT = Path(__file__).resolve().parents[3] / "data" / "02_PROCESSED_DATA"


@router.get("/candidates")
def candidates():
    # Real processed organizer FIRMS data (prepared). P1 scoring/clustering can be layered on top.
    p = ROOT / "ORGANIZER" / "TRACK2_EARTHWATCH" / "firms_normalized.json"
    data = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"detections": []}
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
            "explanation": "Processed organizer FIRMS detection (real data).",
        })
    return {
        "status": "real_data",
        "module": "P1 FireFingerprint",
        "count": len(mapped),
        "total_available": len(data.get("detections") or []),
        "items": mapped,
        "limitations": ["Real normalized detections shown; full clustering/scoring engine wiring can be added next."],
    }
