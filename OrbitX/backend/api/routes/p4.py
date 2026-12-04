import json
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter

from backend.uav_recon import DroneGuardianService, MissionRequest

router = APIRouter()
svc = DroneGuardianService()
RUNS = Path(__file__).resolve().parents[3] / 'data' / '03_MODULE_DATA' / 'P04_DRONEGUARDIAN' / 'runs'

@router.post("/evaluate")
def evaluate(request: MissionRequest):
    result = svc.evaluate(request)
    try:
        RUNS.mkdir(parents=True, exist_ok=True)
        ts = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        payload = result.model_dump() if hasattr(result, 'model_dump') else result
        rec = {'saved_at_utc': ts, 'request': request.model_dump(), 'result': payload}
        (RUNS / f'decision_{request.incident_id}_{ts}.json').write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding='utf-8')
        (RUNS / 'latest_decision.json').write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding='utf-8')
        if isinstance(payload, dict):
            payload['artifact_path'] = str(RUNS / f'decision_{request.incident_id}_{ts}.json')
            return payload
        return rec['result']
    except Exception:
        return result

@router.get("/depots")
def depots():
    return {"depots": [d.model_dump() for d in svc.load_depots()]}

@router.get("/latest")
def latest():
    p = RUNS / 'latest_decision.json'
    if not p.exists():
        return {"status": "no_decision"}
    return json.loads(p.read_text(encoding='utf-8'))
