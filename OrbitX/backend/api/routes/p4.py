from fastapi import APIRouter

from backend.uav_recon import DroneGuardianService, MissionRequest

router = APIRouter()
svc = DroneGuardianService()

@router.post("/evaluate")
def evaluate(request: MissionRequest):
    return svc.evaluate(request)

@router.get("/depots")
def depots():
    return {"depots": [d.model_dump() for d in svc.load_depots()]}
