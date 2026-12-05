import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel

from backend.adaptive_response import MissionAutopilot, MissionState

router = APIRouter()
ap = MissionAutopilot()
RUNS = Path(__file__).resolve().parents[3] / 'data' / '03_MODULE_DATA' / 'P06_MISSIONAUTOPILOT' / 'runs'


class AssessRequest(BaseModel):
    previous: MissionState
    current: MissionState
    inspection_duration_min: float = 10.0
    mission_id: str | None = None
    mission_context: dict[str, Any] | None = None


@router.post("/assess")
def assess(req: AssessRequest):
    event = ap.assess(
        req.previous,
        req.current,
        inspection_duration_min=req.inspection_duration_min,
        mission_context=req.mission_context,
    )
    payload = event.model_dump() if hasattr(event, 'model_dump') else event
    try:
        RUNS.mkdir(parents=True, exist_ok=True)
        ts = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        rec = {'saved_at_utc': ts, 'request': req.model_dump(), 'event': payload}
        name = f"adaptation_{req.current.mission_id}_{ts}.json"
        (RUNS / name).write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding='utf-8')
        (RUNS / 'latest_adaptation.json').write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding='utf-8')
        payload['artifact_path'] = str(RUNS / name)
    except Exception:
        pass
    return payload


@router.get("/latest")
def latest():
    p = RUNS / 'latest_adaptation.json'
    if not p.exists():
        return {"status": "no_event"}
    return json.loads(p.read_text(encoding='utf-8'))
