from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException

from backend.uav_recon import CoverageRequest, SmartSweepService

router = APIRouter()
svc = SmartSweepService()
RUNS = Path(__file__).resolve().parents[3] / 'data' / '03_MODULE_DATA' / 'P05_SMARTSWEEP' / 'runs'
_MISSIONS: dict[str, dict[str, Any]] = {}


def _save(name: str, payload: dict[str, Any]) -> str:
    RUNS.mkdir(parents=True, exist_ok=True)
    p = RUNS / name
    p.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
    return str(p)


@router.post('/plan')
def plan(request: CoverageRequest):
    p = svc.plan(request)
    payload = p.model_dump() if hasattr(p, 'model_dump') else p
    mission = {
        **payload,
        'mission_id': payload.get('mission_id'),
        'incident_id': payload.get('incident_id'),
        'status': 'PLANNED',
        'plan': payload,
        'updated_at_utc': datetime.now(timezone.utc).isoformat().replace('+00:00','Z'),
    }
    _MISSIONS[mission['mission_id']] = mission
    _save(f"plan_{mission['mission_id']}.json", mission)
    _save('latest_plan.json', mission)
    return mission


@router.post('/simulate')
def simulate(request: CoverageRequest, tick_s: float = 5.0):
    p = svc.plan(request)
    plan_payload = p.model_dump() if hasattr(p, 'model_dump') else p
    mission_id = plan_payload.get('mission_id')
    _MISSIONS[mission_id] = {'mission_id': mission_id, 'incident_id': plan_payload.get('incident_id'), 'status': 'SIMULATING', 'plan': plan_payload}
    sim = svc.simulate(p, cruise_speed_kmh=request.cruise_speed_kmh, tick_s=tick_s)
    sim_payload = sim.model_dump() if hasattr(sim, 'model_dump') else sim
    mission = {
        'mission_id': mission_id,
        'incident_id': plan_payload.get('incident_id'),
        'status': 'COMPLETED',
        'plan': plan_payload,
        'simulation': sim_payload,
        'updated_at_utc': datetime.now(timezone.utc).isoformat().replace('+00:00','Z'),
    }
    _MISSIONS[mission_id] = mission
    _save(f"simulation_{mission_id}.json", mission)
    _save('latest_simulation.json', mission)
    return mission


@router.post('/missions/{mission_id}/abort')
def abort(mission_id: str):
    m = _MISSIONS.get(mission_id)
    if not m:
        raise HTTPException(status_code=404, detail='Mission not found')
    m['status'] = 'ABORTED'
    m['updated_at_utc'] = datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
    _save(f"mission_{mission_id}.json", m)
    return m


@router.get('/missions/{mission_id}')
def get_mission(mission_id: str):
    m = _MISSIONS.get(mission_id)
    if not m:
        raise HTTPException(status_code=404, detail='Mission not found')
    return m


@router.get('/missions')
def list_missions():
    return {'items': list(_MISSIONS.values()), 'count': len(_MISSIONS)}
