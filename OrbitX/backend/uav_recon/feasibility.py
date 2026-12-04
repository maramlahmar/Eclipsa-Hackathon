"""P04 mission feasibility evaluation and certificate generation."""

from __future__ import annotations

from datetime import datetime, timezone

from .battery_model import inspection_energy, leg_energy
from .schemas import (
    ConstraintCheck,
    Decision,
    Depot,
    DepotEvaluation,
    LegEstimate,
    MissionFeasibilityCertificate,
    MissionRequest,
    UAVProfile,
    WindCoverageStatus,
)
from .wind_model import bearing_deg, haversine_km, wind_components


def _profile_for_depot(request: MissionRequest, depot: Depot) -> UAVProfile:
    base = request.uav_profile
    return UAVProfile(
        uav_model=depot.uav_model or base.uav_model,
        profile_version=base.profile_version,
        max_battery_min=depot.max_battery_min or base.max_battery_min,
        cruise_airspeed_kmh=depot.cruise_airspeed_kmh or base.cruise_airspeed_kmh,
        sensor_swath_m=depot.sensor_swath_m or base.sensor_swath_m,
        max_safe_wind_kmh=depot.max_safe_wind_kmh or base.max_safe_wind_kmh,
        mandatory_rtb_reserve_pct=(
            depot.mandatory_rtb_reserve_pct
            if depot.mandatory_rtb_reserve_pct is not None
            else base.mandatory_rtb_reserve_pct
        ),
        max_crosswind_kmh=base.max_crosswind_kmh,
        crosswind_limit_is_assumption=base.crosswind_limit_is_assumption,
    )


def _leg_estimate(
    lat1: float, lon1: float, lat2: float, lon2: float, request: MissionRequest, profile: UAVProfile
) -> LegEstimate:
    distance = haversine_km(lat1, lon1, lat2, lon2)
    bearing = bearing_deg(lat1, lon1, lat2, lon2)
    wind = wind_components(bearing, request.wind, profile.cruise_airspeed_kmh)
    energy = leg_energy(distance, wind, profile)
    return LegEstimate(
        distance_km=round(distance, 3),
        bearing_deg=round(bearing, 3),
        duration_min=energy.duration_min,
        energy_pct=energy.energy_pct,
        wind=wind,
    )


def evaluate_depot(request: MissionRequest, depot: Depot) -> DepotEvaluation:
    profile = _profile_for_depot(request, depot)
    assumptions = [
        f"UAV profile: {profile.uav_model} {profile.profile_version} (simulation).",
        "Battery burn modeled as proportional to time in air using profile endurance.",
        "Inspection/hover modeled at same time-burn rate as cruise-equivalent endurance assumption.",
        "Wind treated as constant for the evaluated mission snapshot unless otherwise supplied.",
    ]
    limitations = [
        "Simulation assessment only; not flight authorization.",
        "Depot is not verified as an authorized/available real-world UAV launch site.",
        "Wind grid coverage may be incomplete; missing wind is handled conservatively.",
    ]
    if profile.crosswind_limit_is_assumption:
        assumptions.append(
            f"Crosswind limit {profile.max_crosswind_kmh} km/h is an explicit simulation assumption (no manufacturer-certified Atlas crosswind limit)."
        )

    outbound = _leg_estimate(
        depot.latitude, depot.longitude, request.target_latitude, request.target_longitude, request, profile
    )
    return_leg = _leg_estimate(
        request.target_latitude, request.target_longitude, depot.latitude, depot.longitude, request, profile
    )
    insp = inspection_energy(request.inspection_duration_min, profile)

    constraints: list[ConstraintCheck] = []
    wind_missing = (
        request.wind is None
        or request.wind.coverage_status != WindCoverageStatus.OK
        or outbound.wind.coverage_status != WindCoverageStatus.OK
        or return_leg.wind.coverage_status != WindCoverageStatus.OK
    )

    # Wind constraints
    for label, leg in [("outbound", outbound), ("return", return_leg)]:
        ws = leg.wind.wind_speed_kmh
        if ws is not None:
            constraints.append(
                ConstraintCheck(
                    name=f"{label}_wind_below_max_safe",
                    passed=ws <= profile.max_safe_wind_kmh,
                    hard=True,
                    value=ws,
                    limit=profile.max_safe_wind_kmh,
                    message=f"{label} wind {ws:.2f} km/h <= max safe {profile.max_safe_wind_kmh:.2f} km/h",
                )
            )
            constraints.append(
                ConstraintCheck(
                    name=f"{label}_crosswind_within_assumption",
                    passed=(leg.wind.crosswind_kmh or 0.0) <= profile.max_crosswind_kmh,
                    hard=True,
                    value=leg.wind.crosswind_kmh,
                    limit=profile.max_crosswind_kmh,
                    message=(
                        f"{label} crosswind {float(leg.wind.crosswind_kmh or 0.0):.2f} km/h <= assumed limit {profile.max_crosswind_kmh:.2f} km/h"
                    ),
                )
            )
            constraints.append(
                ConstraintCheck(
                    name=f"{label}_ground_speed_positive",
                    passed=(leg.wind.effective_travel_kmh or 0.0) > 0.0,
                    hard=True,
                    value=leg.wind.ground_speed_kmh,
                    limit="> 0",
                    message=f"{label} ground speed must be positive",
                )
            )
        else:
            constraints.append(
                ConstraintCheck(
                    name=f"{label}_wind_available",
                    passed=False,
                    hard=False,
                    value=leg.wind.coverage_status.value,
                    limit=WindCoverageStatus.OK.value,
                    message=f"{label} wind unavailable/out of coverage; cannot confirm safety.",
                )
            )

    total_energy = None
    total_duration = None
    remaining = None
    reserve_satisfied = False
    if outbound.energy_pct is not None and return_leg.energy_pct is not None and insp.energy_pct is not None:
        total_energy = round(outbound.energy_pct + insp.energy_pct + return_leg.energy_pct, 3)
        total_duration = round((outbound.duration_min or 0) + insp.duration_min + (return_leg.duration_min or 0), 3)
        remaining = round(100.0 - total_energy, 3)
        reserve_satisfied = remaining >= profile.mandatory_rtb_reserve_pct
        constraints.append(
            ConstraintCheck(
                name="endurance_within_battery",
                passed=total_energy <= 100.0,
                hard=True,
                value=total_energy,
                limit=100.0,
                message="Total mission energy must be <= 100% battery.",
            )
        )
        constraints.append(
            ConstraintCheck(
                name="mandatory_rtb_reserve",
                passed=reserve_satisfied,
                hard=True,
                value=remaining,
                limit=profile.mandatory_rtb_reserve_pct,
                message=f"Remaining energy {remaining:.2f}% must be >= reserve {profile.mandatory_rtb_reserve_pct:.2f}%.",
            )
        )
        constraints.append(
            ConstraintCheck(
                name="endurance_within_max_minutes",
                passed=total_duration <= profile.max_battery_min,
                hard=True,
                value=total_duration,
                limit=profile.max_battery_min,
                message="Total mission duration must be <= max endurance.",
            )
        )
    else:
        constraints.append(
            ConstraintCheck(
                name="energy_computable",
                passed=False,
                hard=False,
                value=None,
                limit="computable",
                message="Mission energy cannot be computed because required wind/time inputs are missing.",
            )
        )

    hard_fail = any(c.hard and not c.passed for c in constraints)
    missing_input = wind_missing or total_energy is None
    if hard_fail:
        decision = Decision.NO_GO
        feasible = False
    elif missing_input:
        decision = Decision.CONDITIONAL
        feasible = False
    else:
        decision = Decision.GO
        feasible = True

    ranking_score = None
    if decision == Decision.GO and remaining is not None and total_duration is not None:
        # Higher is better: reserve margin dominant, then shorter time.
        margin = remaining - profile.mandatory_rtb_reserve_pct
        ranking_score = round(margin * 10.0 - total_duration * 0.1 - outbound.distance_km * 0.05, 4)

    if wind_missing:
        limitations.append("Wind was missing/out of coverage; result is conservative and not GO.")

    return DepotEvaluation(
        depot_id=depot.depot_id,
        depot_name=depot.name,
        distance_km=outbound.distance_km,
        outbound=outbound,
        inspection_duration_min=request.inspection_duration_min,
        inspection_energy_pct=insp.energy_pct,
        return_leg=return_leg,
        total_duration_min=total_duration,
        total_energy_pct=total_energy,
        required_reserve_pct=profile.mandatory_rtb_reserve_pct,
        remaining_energy_pct=remaining,
        reserve_satisfied=reserve_satisfied,
        decision=decision,
        feasible=feasible,
        constraints=constraints,
        assumptions=assumptions,
        limitations=limitations,
        ranking_score=ranking_score,
    )


def evaluate_depots(request: MissionRequest, depots: list[Depot]) -> list[DepotEvaluation]:
    evals = [evaluate_depot(request, d) for d in depots]
    # Sort: GO first by ranking desc, then CONDITIONAL, then NO_GO; stable by distance.
    order = {Decision.GO: 0, Decision.CONDITIONAL: 1, Decision.NO_GO: 2}
    evals.sort(
        key=lambda e: (
            order[e.decision],
            -(e.ranking_score if e.ranking_score is not None else -1e9),
            e.total_duration_min if e.total_duration_min is not None else 1e9,
            e.distance_km,
            e.depot_id,
        )
    )
    return evals


def build_certificate(request: MissionRequest, depots: list[Depot]) -> MissionFeasibilityCertificate:
    evaluations = evaluate_depots(request, depots)
    selected = evaluations[0] if evaluations else None
    if not evaluations:
        selected_decision = Decision.NO_GO
        reasons = ["No candidate depots supplied."]
        selected_id = None
    else:
        selected_decision = selected.decision if selected else Decision.NO_GO
        selected_id = selected.depot_id if selected else None
        reasons = [c.message for c in selected.constraints if not c.passed][:8] if selected else []
        if selected and selected.decision == Decision.GO:
            reasons = [
                f"Selected {selected.depot_id}: all hard constraints satisfied with reserve margin {float(selected.remaining_energy_pct or 0) - selected.required_reserve_pct:.2f}%."
            ]

    assumptions = []
    limitations = []
    if selected:
        assumptions = selected.assumptions
        limitations = selected.limitations
    if not any(d.decision == Decision.GO for d in evaluations):
        limitations.append("No GO depot found; mission not approved as proposed.")

    return MissionFeasibilityCertificate(
        generated_at_utc=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        incident_id=request.incident_id,
        target={"latitude": request.target_latitude, "longitude": request.target_longitude},
        uav_profile=request.uav_profile,
        depots_evaluated=evaluations,
        selected_depot_id=selected_id,
        selected_decision=selected_decision,
        decision_reasons=reasons,
        assumptions=assumptions,
        limitations=limitations,
    )
