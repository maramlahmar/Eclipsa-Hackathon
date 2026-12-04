"""UAV recon module - P04 Drone Guardian, P05/P06 placeholders."""

from .engine import DroneGuardianService
from .feasibility import build_certificate, evaluate_depot, evaluate_depots
from .schemas import (
    Decision,
    Depot,
    DepotEvaluation,
    MissionFeasibilityCertificate,
    MissionRequest,
    UAVProfile,
    WindSample,
)

__all__ = [
    "Decision",
    "Depot",
    "DepotEvaluation",
    "DroneGuardianService",
    "MissionFeasibilityCertificate",
    "MissionRequest",
    "UAVProfile",
    "WindSample",
    "build_certificate",
    "evaluate_depot",
    "evaluate_depots",
]
