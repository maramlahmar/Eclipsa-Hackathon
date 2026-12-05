"""Pydantic schemas for P04 Drone Guardian."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class Decision(str, Enum):
    GO = "GO"
    CONDITIONAL = "CONDITIONAL"
    NO_GO = "NO_GO"


class WindCoverageStatus(str, Enum):
    OK = "ok"
    OUT_OF_COVERAGE = "out_of_coverage"
    MISSING = "missing"


class UAVProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    uav_model: str = "Atlas-Recon-X1"
    profile_version: str = "organizer-sim-v1"
    max_battery_min: float = Field(default=55.0, gt=0)
    cruise_airspeed_kmh: float = Field(default=65.0, gt=0)
    sensor_swath_m: float = Field(default=450.0, gt=0)
    max_safe_wind_kmh: float = Field(default=42.0, gt=0)
    mandatory_rtb_reserve_pct: float = Field(default=20.0, ge=0, le=100)
    # PRD: no manufacturer-certified crosswind limit for Atlas profile.
    # Explicit configurable simulation assumption.
    max_crosswind_kmh: float = Field(default=20.0, gt=0)
    crosswind_limit_is_assumption: bool = True


class Depot(BaseModel):
    model_config = ConfigDict(extra="ignore")

    depot_id: str
    name: str
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    uav_model: str = "Atlas-Recon-X1"
    max_battery_min: float | None = Field(default=None, gt=0)
    cruise_airspeed_kmh: float | None = Field(default=None, gt=0)
    sensor_swath_m: float | None = Field(default=None, gt=0)
    max_safe_wind_kmh: float | None = Field(default=None, gt=0)
    mandatory_rtb_reserve_pct: float | None = Field(default=None, ge=0, le=100)
    coordinate_confidence: str = "organizer_provided_unverified"
    availability_status: str = "unknown"
    authorization_status: str = "not_authorized_for_real_flight"
    is_simulation_depot: bool = True
    source_file: str | None = None


class WindSample(BaseModel):
    model_config = ConfigDict(extra="forbid")

    wind_speed_kmh: float | None = Field(default=None, ge=0)
    wind_bearing_deg: float | None = Field(default=None, ge=0, lt=360)
    timestamp_utc: str | None = None
    source: str = "unknown"
    coverage_status: WindCoverageStatus = WindCoverageStatus.MISSING
    note: str | None = None
    # Provenance (organizer grid / real source). Additive, never fabricated.
    source_file: str | None = None
    source_row_number: str | int | None = None
    grid_id: str | None = None
    grid_latitude: float | None = None
    grid_longitude: float | None = None
    distance_km: float | None = None
    original_units: dict[str, str] | None = None
    is_primary_source: bool | None = None
    source_kind: str | None = None


class MissionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    incident_id: str = "incident-unknown"
    target_latitude: float = Field(ge=-90, le=90)
    target_longitude: float = Field(ge=-180, le=180)
    inspection_duration_min: float = Field(default=10.0, ge=0)
    depots: list[Depot] | None = None
    uav_profile: UAVProfile = Field(default_factory=UAVProfile)
    # Optional explicit wind. If omitted, engine tries wind grid lookup.
    wind: WindSample | None = None
    wind_timestamp_utc: str | None = None


class WindComponent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    wind_speed_kmh: float | None = None
    wind_bearing_deg: float | None = None
    headwind_kmh: float | None = None
    crosswind_kmh: float | None = None
    tailwind_kmh: float | None = None
    ground_speed_kmh: float | None = None
    effective_travel_kmh: float | None = None
    coverage_status: WindCoverageStatus
    note: str | None = None
    # provenance (additive)
    source_file: str | None = None
    source_row_number: str | int | None = None
    grid_id: str | None = None
    grid_latitude: float | None = None
    grid_longitude: float | None = None
    distance_km: float | None = None
    source_kind: str | None = None
    is_primary_source: bool | None = None


class LegEstimate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    distance_km: float = Field(ge=0)
    bearing_deg: float = Field(ge=0, lt=360)
    duration_min: float | None = Field(default=None, ge=0)
    energy_pct: float | None = Field(default=None, ge=0)
    wind: WindComponent


class ConstraintCheck(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    passed: bool
    hard: bool = True
    value: str | float | int | bool | None = None
    limit: str | float | int | bool | None = None
    message: str


class DepotEvaluation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    depot_id: str
    depot_name: str
    distance_km: float = Field(ge=0)
    outbound: LegEstimate
    inspection_duration_min: float = Field(ge=0)
    inspection_energy_pct: float | None = Field(default=None, ge=0)
    return_leg: LegEstimate
    total_duration_min: float | None = Field(default=None, ge=0)
    total_energy_pct: float | None = Field(default=None, ge=0)
    required_reserve_pct: float = Field(ge=0, le=100)
    remaining_energy_pct: float | None = None
    reserve_satisfied: bool
    decision: Decision
    feasible: bool
    constraints: list[ConstraintCheck]
    assumptions: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    ranking_score: float | None = None


class MissionFeasibilityCertificate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    certificate_version: str = "p04-v1"
    generated_at_utc: str
    incident_id: str
    target: dict[str, float]
    uav_profile: UAVProfile
    depots_evaluated: list[DepotEvaluation]
    selected_depot_id: str | None = None
    selected_decision: Decision
    decision_reasons: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    human_review_required: bool = True
    human_review_note: str = (
        "Simulation assessment only. Not flight authorization. "
        "Competent authority and qualified operator review required."
    )


# ---------------- P05 SmartSweep ----------------

class CoverageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    incident_id: str = "incident-unknown"
    # Polygon as list of [lat, lon] points; first/last may be same.
    target_polygon: list[list[float]]
    sensor_swath_m: float = Field(default=450.0, gt=0)
    overlap: float = Field(default=0.2, ge=0.0, lt=1.0)
    cruise_speed_kmh: float = Field(default=65.0, gt=0)
    altitude_m: float = Field(default=120.0, gt=0)
    start_latitude: float | None = None
    start_longitude: float | None = None
    # Optional organizer context persisted with the mission record (P05-FR evidence/provenance).
    feasibility_context: dict[str, Any] | None = None
    evidence_context: dict[str, Any] | None = None


class RouteWaypoint(BaseModel):
    model_config = ConfigDict(extra="forbid")

    seq: int
    latitude: float
    longitude: float
    kind: Literal["transit", "scan", "turn"] = "scan"


class CoveragePlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mission_id: str = "MISSION-UNKNOWN"
    plan_version: str = "p05-v1"
    generated_at_utc: str
    incident_id: str
    sensor_swath_m: float
    overlap: float
    route_spacing_m: float
    target_area_m2: float
    covered_area_m2: float
    coverage_pct: float
    uncovered_area_m2: float
    route: list[RouteWaypoint]
    route_length_m: float
    estimated_duration_min: float
    assumptions: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class TelemetryFrame(BaseModel):
    model_config = ConfigDict(extra="forbid")

    seq: int
    timestamp_sim_s: float
    latitude: float
    longitude: float
    speed_kmh: float
    battery_pct: float
    progress_pct: float
    coverage_pct: float
    phase: Literal["transit", "scanning", "turn", "complete"]


class SimulationResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    simulation_version: str = "p05-sim-v1"
    deterministic: bool = True
    frames: list[TelemetryFrame]
    total_duration_s: float
    final_battery_pct: float
    final_coverage_pct: float
