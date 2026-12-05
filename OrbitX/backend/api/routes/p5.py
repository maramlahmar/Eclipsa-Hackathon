from __future__ import annotations

import json
from fastapi import APIRouter, HTTPException

from backend.uav_recon import CoverageRequest, SmartSweepService
from backend.uav_recon import mission_store
from backend.uav_recon.mission_store import (
    SIMULATION_STATUS_ABORTED,
    SIMULATION_STATUS_COMPLETED,
    SIMULATION_STATUS_NOT_STARTED,
    MISSION_STATUS_ABORTED,
    MISSION_STATUS_PLANNED,
    MISSION_STATUS_SIMULATED,
    load_mission,
    list_missions,
    save_mission,
    utc_now,
    validate_mission_id,
)

router = APIRouter()
svc = SmartSweepService()


def _payload(result) -> dict:
    return result.model_dump() if hasattr(result, "model_dump") else result


def _write_artifact(name: str, payload: dict) -> None:
    mission_store.MISSIONS_RUNS_DIR.mkdir(parents=True, exist_ok=True)
    path = mission_store.MISSIONS_RUNS_DIR / name
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


@router.post("/plan")
def plan(request: CoverageRequest):
    result = svc.plan(request)
    payload = _payload(result)
    mission = dict(payload)
    mission["mission_id"] = payload.get("mission_id")
    mission["incident_id"] = payload.get("incident_id") or "incident-unknown"
    mission["status"] = MISSION_STATUS_PLANNED
    mission["plan"] = payload
    mission["simulation"] = None
    mission["simulation_status"] = SIMULATION_STATUS_NOT_STARTED
    mission["planning_request"] = request.model_dump()
    mission["feasibility_context"] = request.feasibility_context
    mission["evidence_context"] = request.evidence_context
    mission["created_at_utc"] = payload.get("generated_at_utc") or mission_store.utc_now()
    mission["updated_at_utc"] = mission_store.utc_now()
    save_mission(mission)
    _write_artifact(f"plan_{mission['mission_id']}.json", mission)
    _write_artifact("latest_plan.json", mission)
    return mission


@router.post("/simulate")
def simulate(request: CoverageRequest, tick_s: float = 5.0):
    plan_obj = svc.plan(request)
    plan_payload = _payload(plan_obj)
    mission_id = plan_payload.get("mission_id")
    simulation = svc.simulate(plan_obj, cruise_speed_kmh=request.cruise_speed_kmh, tick_s=tick_s)
    simulation_payload = _payload(simulation)
    mission = dict(plan_payload)
    mission["mission_id"] = mission_id
    mission["incident_id"] = plan_payload.get("incident_id")
    mission["status"] = MISSION_STATUS_SIMULATED
    mission["plan"] = plan_payload
    mission["simulation"] = simulation_payload
    mission["simulation_status"] = SIMULATION_STATUS_COMPLETED
    mission["planning_request"] = request.model_dump()
    mission["feasibility_context"] = request.feasibility_context
    mission["evidence_context"] = request.evidence_context
    mission["created_at_utc"] = plan_payload.get("generated_at_utc") or mission_store.utc_now()
    mission["updated_at_utc"] = mission_store.utc_now()
    save_mission(mission)
    _write_artifact(f"simulation_{mission_id}.json", mission)
    _write_artifact("latest_simulation.json", mission)
    return mission


@router.post("/missions/{mission_id}/abort")
def abort(mission_id: str):
    try:
        mid = validate_mission_id(mission_id)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid mission_id format: {mission_id}")
    try:
        mission = load_mission(mid)
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    if not mission:
        raise HTTPException(status_code=404, detail="Mission not found")
    mission["status"] = MISSION_STATUS_ABORTED
    if mission.get("simulation") is not None:
        mission["simulation_status"] = SIMULATION_STATUS_ABORTED
    mission["updated_at_utc"] = mission_store.utc_now()
    save_mission(mission)
    _write_artifact(f"plan_{mid}.json", mission)
    _write_artifact("latest_plan.json", mission)
    return mission


@router.get("/missions/{mission_id}")
def get_mission(mission_id: str):
    try:
        mid = validate_mission_id(mission_id)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid mission_id format: {mission_id}")
    try:
        mission = load_mission(mid)
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    if not mission:
        raise HTTPException(status_code=404, detail="Mission not found")
    return mission


@router.get("/missions")
def missions():
    items = list_missions()
    return {"items": items, "count": len(items)}
