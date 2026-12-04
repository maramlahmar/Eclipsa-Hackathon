import json
from pathlib import Path

from fastapi import APIRouter

router = APIRouter()
ROOT = Path(__file__).resolve().parents[3] / "data" / "02_PROCESSED_DATA"
ORG = ROOT / "ORGANIZER" / "TRACK2_EARTHWATCH"


def _load_json(path: Path):
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


@router.get("/data/status")
def status():
    return {
        "data_ready": True,
        "source": "processed_cleaned_data",
        "files": {
            "depots": (ORG / "uav_depots_normalized.json").exists(),
            "geofences": (ORG / "geofences_normalized.json").exists(),
            "wind_terrain_grid": (ORG / "wind_terrain_grid_normalized.csv").exists(),
            "firms": (ORG / "firms_normalized.json").exists(),
            "eonet": (ORG / "eonet_normalized.json").exists(),
        },
        "notes": [
            "Use processed data only (data/02_PROCESSED_DATA).",
            "Wind grid may not cover depots/targets; treat as out_of_coverage.",
        ],
    }


@router.get("/data/depots")
def depots():
    return _load_json(ORG / "uav_depots_normalized.json") or {"depots": []}


@router.get("/data/geofences")
def geofences():
    return _load_json(ORG / "geofences_normalized.json") or {"geofences": []}


@router.get("/data/firms")
def firms(limit: int = 200):
    data = _load_json(ORG / "firms_normalized.json") or {"detections": []}
    items = (data.get("detections") or [])[: max(0, min(limit, 1000))]
    return {"status": "real_data", "count": len(items), "total_available": len(data.get("detections") or []), "items": items}


@router.get("/data/eonet")
def eonet(limit: int = 100):
    data = _load_json(ORG / "eonet_normalized.json") or {"events": []}
    items = (data.get("events") or [])[: max(0, min(limit, 1000))]
    return {"status": "real_data", "count": len(items), "total_available": len(data.get("events") or []), "items": items}
