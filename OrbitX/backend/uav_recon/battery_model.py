"""Estimate mission energy and return reserve for P04."""

from __future__ import annotations

from dataclasses import dataclass

from .schemas import UAVProfile, WindComponent, WindCoverageStatus


@dataclass(frozen=True)
class EnergyEstimate:
    duration_min: float | None
    energy_pct: float | None
    feasible: bool
    reason: str | None = None


def leg_energy(distance_km: float, wind: WindComponent, profile: UAVProfile) -> EnergyEstimate:
    """Estimate one travel leg using effective ground speed.

    Simplified simulation model: battery burn is proportional to time in air.
    A more detailed model would separate hover/cruise power, but PRD provides
    only endurance/airspeed/reserve; we keep the assumption explicit.
    """
    if wind.coverage_status != WindCoverageStatus.OK or wind.effective_travel_kmh is None:
        return EnergyEstimate(None, None, False, "wind_unavailable")
    gs = wind.effective_travel_kmh
    if gs <= 0:
        return EnergyEstimate(None, None, False, "ground_speed_non_positive")
    duration = distance_km / gs * 60.0
    energy = duration / profile.max_battery_min * 100.0
    return EnergyEstimate(round(duration, 3), round(energy, 3), True, None)


def inspection_energy(inspection_duration_min: float, profile: UAVProfile) -> EnergyEstimate:
    if inspection_duration_min < 0:
        return EnergyEstimate(None, None, False, "invalid_inspection_duration")
    energy = inspection_duration_min / profile.max_battery_min * 100.0
    return EnergyEstimate(round(inspection_duration_min, 3), round(energy, 3), True, None)
