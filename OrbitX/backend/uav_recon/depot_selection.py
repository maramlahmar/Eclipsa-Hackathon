"""Select best feasible supplied depot for P04."""

from __future__ import annotations

from .feasibility import build_certificate, evaluate_depots
from .schemas import Decision, Depot, DepotEvaluation, MissionFeasibilityCertificate, MissionRequest


def rank_depots(request: MissionRequest, depots: list[Depot]) -> list[DepotEvaluation]:
    return evaluate_depots(request, depots)


def select_best_depot(request: MissionRequest, depots: list[Depot]) -> DepotEvaluation | None:
    ranked = rank_depots(request, depots)
    return ranked[0] if ranked else None


def select_best_feasible_depot(request: MissionRequest, depots: list[Depot]) -> DepotEvaluation | None:
    ranked = rank_depots(request, depots)
    for item in ranked:
        if item.decision == Decision.GO:
            return item
    return None


def mission_certificate(request: MissionRequest, depots: list[Depot]) -> MissionFeasibilityCertificate:
    return build_certificate(request, depots)
