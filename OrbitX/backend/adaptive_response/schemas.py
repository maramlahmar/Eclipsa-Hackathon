"""Schemas for P06 Mission Autopilot."""

from __future__ import annotations

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class MissionPhase(str, Enum):
    PLANNED = "PLANNED"
    IN_FLIGHT = "IN_FLIGHT"
    SCANNING = "SCANNING"
    RETURNING = "RETURNING"
    COMPLETED = "COMPLETED"
    ABORTED = "ABORTED"


class AdaptationDecision(str, Enum):
    CONTINUE = "CONTINUE"
    REPLAN = "REPLAN"
    RETURN_TO_BASE = "RETURN_TO_BASE"
    DO_NOT_LAUNCH = "DO_NOT_LAUNCH"


class MissionState(BaseModel):
    model_config = ConfigDict(extra="ignore")

    mission_id: str
    incident_id: str
    phase: MissionPhase = MissionPhase.PLANNED
    depot_id: str | None = None
    target_latitude: float
    target_longitude: float
    battery_pct: float = Field(ge=0, le=100)
    wind_speed_kmh: float | None = None
    wind_bearing_deg: float | None = None
    wind_coverage_status: str | None = None
    route_version: int = 1
    telemetry_timestamp_utc: str | None = None
    notes: list[str] = Field(default_factory=list)


class MaterialChange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: str
    severity: Literal["info", "warning", "critical"] = "warning"
    details: dict[str, Any] = Field(default_factory=dict)


class AdaptationEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    timestamp_utc: str
    mission_id: str
    trigger_changes: list[MaterialChange]
    previous_state: dict[str, Any]
    new_state: dict[str, Any]
    decision: AdaptationDecision
    explanation: list[str]
    p4_decision: str | None = None
    p5_plan_version: str | None = None
    route_regenerated: bool = False
    mission_status: str | None = None
    simulation_status: str | None = None
