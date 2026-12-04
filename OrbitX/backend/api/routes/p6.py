from fastapi import APIRouter
from pydantic import BaseModel

from backend.adaptive_response import MissionAutopilot, MissionState

router = APIRouter()
ap = MissionAutopilot()

class AssessRequest(BaseModel):
    previous: MissionState
    current: MissionState
    inspection_duration_min: float = 10.0

@router.post("/assess")
def assess(req: AssessRequest):
    return ap.assess(req.previous, req.current, inspection_duration_min=req.inspection_duration_min)
