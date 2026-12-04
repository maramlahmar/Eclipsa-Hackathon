from fastapi import APIRouter

from backend.uav_recon import CoverageRequest, SmartSweepService

router = APIRouter()
svc = SmartSweepService()

@router.post("/plan")
def plan(request: CoverageRequest):
    return svc.plan(request)

@router.post("/simulate")
def simulate(request: CoverageRequest, tick_s: float = 5.0):
    plan = svc.plan(request)
    sim = svc.simulate(plan, cruise_speed_kmh=request.cruise_speed_kmh, tick_s=tick_s)
    return {"plan": plan.model_dump(), "simulation": sim.model_dump()}
