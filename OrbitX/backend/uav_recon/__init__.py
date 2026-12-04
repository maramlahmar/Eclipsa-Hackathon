"""UAV recon module - P04 Drone Guardian, P05 SmartSweep, P06 placeholders."""

from .engine import DroneGuardianService, SmartSweepService
from .feasibility import build_certificate, evaluate_depot, evaluate_depots
from .schemas import (
    CoveragePlan,
    CoverageRequest,
    Decision,
    Depot,
    DepotEvaluation,
    MissionFeasibilityCertificate,
    MissionRequest,
    SimulationResult,
    UAVProfile,
    WindSample,
)

__all__ = [
    "CoveragePlan",
    "CoverageRequest",
    "Decision",
    "Depot",
    "DepotEvaluation",
    "DroneGuardianService",
    "MissionFeasibilityCertificate",
    "MissionRequest",
    "SimulationResult",
    "SmartSweepService",
    "UAVProfile",
    "WindSample",
    "build_certificate",
    "evaluate_depot",
    "evaluate_depots",
]
