import json
from pathlib import Path
from fastapi import APIRouter

router = APIRouter()
ROOT = Path(__file__).resolve().parents[2] / "data" / "02_PROCESSED_DATA" / "ORGANIZER" / "TRACK2_EARTHWATCH"

def _load(name: str):
    p = ROOT / name
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))

@router.get("/data/depots")
def depots():
    return _load("uav_depots_normalized.json") or {"depots": []}

@router.get("/data/geofences")
def geofences():
    return _load("geofences_normalized.json") or {"geofences": []}

@router.get("/data/status")
def status():
    return {
        "data_ready": True,
        "source": "processed_organizer_data",
        "files": {
            "depots": (ROOT / "uav_depots_normalized.json").exists(),
            "geofences": (ROOT / "geofences_normalized.json").exists(),
            "wind_terrain_grid": (ROOT / "wind_terrain_grid_normalized.csv").exists(),
        },
        "notes": [
            "Use processed data only.",
            "Wind grid may not cover depots/targets; treat as out_of_coverage.",
        ],
    }
