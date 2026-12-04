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
            "geofences": (ORG / "geofences_normalized.geojson").exists(),
            "wind_terrain_grid": (ORG / "wind_terrain_grid_normalized.csv").exists(),
            "firms": (ORG / "firms_thermal_detections_normalized.csv").exists(),
            "eonet": (ORG / "eonet_curated_events_normalized.json").exists(),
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
    return _load_json(ORG / "geofences_normalized.geojson") or {"type":"FeatureCollection","features":[]}


@router.get("/data/firms")
def firms(limit: int = 200):
    p = ORG / "firms_thermal_detections_normalized.csv"
    items = []
    if p.exists():
        import csv
        with p.open(encoding="utf-8", newline="") as f:
            for i, row in enumerate(csv.DictReader(f)):
                if i >= max(0, min(limit, 1000)):
                    break
                # normalize field names to frontend expectation
                items.append({
                    "id": row.get("detection_id"),
                    "latitude": float(row["latitude"]) if row.get("latitude") else None,
                    "longitude": float(row["longitude"]) if row.get("longitude") else None,
                    "acq_datetime_utc": row.get("acq_datetime_utc"),
                    "confidence_label": row.get("confidence_class") or row.get("confidence_raw"),
                    "frp_mw": float(row["frp_mw"]) if row.get("frp_mw") else None,
                    "source": row.get("satellite") or row.get("source_file"),
                    "brightness": None,
                })
        total = sum(1 for _ in p.open(encoding="utf-8")) - 1
    else:
        data = _load_json(ORG / "firms_normalized.json") or {"detections": []}
        items = (data.get("detections") or [])[: max(0, min(limit, 1000))]
        total = len(data.get("detections") or [])
    return {"status": "real_data", "count": len(items), "total_available": max(0,total), "items": items}


@router.get("/data/eonet")
def eonet(limit: int = 100):
    data = _load_json(ORG / "eonet_curated_events_normalized.json") or _load_json(ORG / "eonet_normalized.json") or {"events": []}
    items = (data.get("events") or [])[: max(0, min(limit, 1000))]
    return {"status": "real_data", "count": len(items), "total_available": len(data.get("events") or []), "items": items}
