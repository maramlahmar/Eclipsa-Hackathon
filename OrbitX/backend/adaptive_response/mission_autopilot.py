"""P06 Mission Autopilot: rule-based monitoring and adaptation."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from backend.uav_recon import (
    CoverageRequest,
    Decision,
    DroneGuardianService,
    MissionRequest,
    SmartSweepService,
)

from .schemas import AdaptationDecision, AdaptationEvent, MaterialChange, MissionPhase, MissionState


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class MissionAutopilot:
    def __init__(
        self,
        p4: DroneGuardianService | None = None,
        p5: SmartSweepService | None = None,
        wind_change_kmh: float = 8.0,
        battery_critical_pct: float = 25.0,
        target_move_km: float = 0.5,
    ) -> None:
        self.p4 = p4 or DroneGuardianService()
        self.p5 = p5 or SmartSweepService()
        self.wind_change_kmh = wind_change_kmh
        self.battery_critical_pct = battery_critical_pct
        self.target_move_km = target_move_km

    @staticmethod
    def _km_distance(lat1, lon1, lat2, lon2):
        # simple haversine duplicate to avoid import cycles; small and deterministic
        import math
        r = 6371.0088
        phi1, phi2 = math.radians(lat1), math.radians(lat2)
        dphi = math.radians(lat2 - lat1)
        dl = math.radians(lon2 - lon1)
        a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dl / 2) ** 2
        return 2 * r * math.asin(min(1.0, math.sqrt(a)))

    def detect_changes(self, prev: MissionState, new: MissionState) -> list[MaterialChange]:
        changes: list[MaterialChange] = []
        if new.battery_pct <= self.battery_critical_pct and new.battery_pct < prev.battery_pct:
            changes.append(MaterialChange(type="battery_low", severity="critical", details={"battery_pct": new.battery_pct}))
        if prev.wind_coverage_status != new.wind_coverage_status and new.wind_coverage_status in {None, "out_of_coverage", "missing"}:
            changes.append(MaterialChange(type="wind_unavailable", severity="critical", details={"status": new.wind_coverage_status}))
        if prev.wind_speed_kmh is not None and new.wind_speed_kmh is not None:
            delta = abs(new.wind_speed_kmh - prev.wind_speed_kmh)
            if delta >= self.wind_change_kmh:
                sev = "critical" if new.wind_speed_kmh >= 42 else "warning"
                changes.append(MaterialChange(type="wind_change", severity=sev, details={"delta_kmh": delta, "new_wind_kmh": new.wind_speed_kmh}))
        moved = self._km_distance(prev.target_latitude, prev.target_longitude, new.target_latitude, new.target_longitude)
        if moved >= self.target_move_km:
            changes.append(MaterialChange(type="target_moved", severity="warning", details={"distance_km": round(moved, 3)}))
        if prev.depot_id != new.depot_id:
            changes.append(MaterialChange(type="depot_changed", severity="warning", details={"from": prev.depot_id, "to": new.depot_id}))
        if prev.phase != new.phase:
            changes.append(MaterialChange(type="phase_change", severity="info", details={"from": prev.phase.value, "to": new.phase.value}))
        return changes

    def _apply_mission_context(self, new: MissionState, mission_context: dict[str, Any]) -> MissionState:
        """Overlay a persisted/real P05 mission context onto the current mission state."""
        updates: dict[str, Any] = {}
        if mission_context.get("mission_id"):
            updates["mission_id"] = str(mission_context["mission_id"])
        if mission_context.get("incident_id"):
            updates["incident_id"] = str(mission_context["incident_id"])
        phase_value = mission_context.get("phase")
        phase = MissionPhase.PLANNED
        if phase_value:
            try:
                phase = MissionPhase(str(phase_value))
            except Exception:
                phase = MissionPhase.PLANNED
        updates["phase"] = phase
        if mission_context.get("battery_pct") is not None:
            updates["battery_pct"] = float(mission_context["battery_pct"])
        if mission_context.get("depot_id") is not None:
            updates["depot_id"] = str(mission_context["depot_id"])
        if mission_context.get("target_latitude") is not None:
            updates["target_latitude"] = float(mission_context["target_latitude"])
        if mission_context.get("target_longitude") is not None:
            updates["target_longitude"] = float(mission_context["target_longitude"])
        if mission_context.get("wind_speed_kmh") is not None:
            updates["wind_speed_kmh"] = float(mission_context["wind_speed_kmh"])
        if mission_context.get("wind_bearing_deg") is not None:
            updates["wind_bearing_deg"] = float(mission_context["wind_bearing_deg"])
        if mission_context.get("wind_coverage_status") is not None:
            updates["wind_coverage_status"] = str(mission_context["wind_coverage_status"])
        updates["route_version"] = int(mission_context.get("route_version") or new.route_version)
        if mission_context.get("telemetry_timestamp_utc"):
            updates["telemetry_timestamp_utc"] = str(mission_context["telemetry_timestamp_utc"])
        return new.model_copy(update=updates)

    def assess(
        self,
        prev: MissionState,
        new: MissionState,
        inspection_duration_min: float = 10.0,
        mission_context: dict[str, Any] | None = None,
    ) -> AdaptationEvent:
        if mission_context:
            new = self._apply_mission_context(new, mission_context)
        changes = self.detect_changes(prev, new)
        explanation: list[str] = []
        route_regenerated = False
        p5_version = None

        # If no material change (except info), continue only when safety context allows it.
        material = [c for c in changes if c.severity in {"warning", "critical"}]
        mission_status_value = str(mission_context.get("status") or mission_context.get("mission_status")) if mission_context and (mission_context.get("status") or mission_context.get("mission_status")) else None
        simulation_status_value = str(mission_context.get("simulation_status")) if mission_context and mission_context.get("simulation_status") else None
        p4_decision_ctx = str(mission_context.get("p4_decision")) if mission_context and mission_context.get("p4_decision") else None
        if not material:
            # Reconcile with P4/mission safety context (no silent contradiction).
            if p4_decision_ctx == "NO_GO" or mission_status_value in {"blocked", "invalid"}:
                explanation.append("P4 feasibility is NO-GO or mission is blocked; continuation not allowed.")
                if mission_context and mission_context.get("p4_reasons"):
                    for r in (mission_context.get("p4_reasons") or [])[:3]:
                        if isinstance(r, str):
                            explanation.append(f"P4: {r}")
                decision = AdaptationDecision.DO_NOT_LAUNCH if new.phase == MissionPhase.PLANNED else AdaptationDecision.RETURN_TO_BASE
                return AdaptationEvent(
                    timestamp_utc=_utc_now(),
                    mission_id=new.mission_id,
                    trigger_changes=changes,
                    previous_state=prev.model_dump(),
                    new_state=new.model_dump(),
                    decision=decision,
                    explanation=explanation,
                    p4_decision=p4_decision_ctx,
                    route_regenerated=False,
                    mission_status=mission_status_value,
                    simulation_status=simulation_status_value,
                )
            if p4_decision_ctx == "CONDITIONAL" or mission_status_value == "partial":
                explanation.append("P4 feasibility is CONDITIONAL / mission context incomplete; conservative hold until resolved.")
                if mission_context and mission_context.get("p4_reasons"):
                    for r in (mission_context.get("p4_reasons") or [])[:2]:
                        if isinstance(r, str):
                            explanation.append(f"P4: {r}")
                decision = AdaptationDecision.DO_NOT_LAUNCH if new.phase == MissionPhase.PLANNED else AdaptationDecision.RETURN_TO_BASE
                return AdaptationEvent(
                    timestamp_utc=_utc_now(),
                    mission_id=new.mission_id,
                    trigger_changes=changes,
                    previous_state=prev.model_dump(),
                    new_state=new.model_dump(),
                    decision=decision,
                    explanation=explanation,
                    p4_decision=p4_decision_ctx,
                    route_regenerated=False,
                    mission_status=mission_status_value,
                    simulation_status=simulation_status_value,
                )
            if p4_decision_ctx == "GO":
                explanation.append("P4 feasibility is GO and no material mission-state change detected.")
            elif p4_decision_ctx:
                explanation.append(f"P4 decision: {p4_decision_ctx}. No material mission-state change detected.")
            else:
                explanation.append("No material mission-state change detected. P4 decision unavailable; no continuation claim made.")
            return AdaptationEvent(
                timestamp_utc=_utc_now(),
                mission_id=new.mission_id,
                trigger_changes=changes,
                previous_state=prev.model_dump(),
                new_state=new.model_dump(),
                decision=AdaptationDecision.CONTINUE if p4_decision_ctx == "GO" else AdaptationDecision.DO_NOT_LAUNCH,
                explanation=explanation,
                p4_decision=p4_decision_ctx,
                route_regenerated=False,
                mission_status=mission_status_value,
                simulation_status=simulation_status_value,
            )

        # P4 reassessment always requested on material change (PRD P06-FR-04)
        p4_req = MissionRequest(
            incident_id=new.incident_id,
            target_latitude=new.target_latitude,
            target_longitude=new.target_longitude,
            inspection_duration_min=inspection_duration_min,
        )
        p4_cert = self.p4.evaluate(p4_req)
        explanation.append(f"P4 reassessment requested due to material change: {[c.type for c in material]}.")
        explanation.extend(p4_cert.decision_reasons[:3])

        hard_fail = any(c.hard and not c.passed for e in p4_cert.depots_evaluated[:1] for c in e.constraints)
        selected_decision = p4_cert.selected_decision

        if selected_decision == Decision.NO_GO or hard_fail or new.battery_pct <= self.battery_critical_pct:
            decision = AdaptationDecision.DO_NOT_LAUNCH if new.phase == MissionPhase.PLANNED else AdaptationDecision.RETURN_TO_BASE
            explanation.append("Hard safety constraint violated or P4 NO-GO/battery critical; conservative safety decision applied.")
        elif selected_decision == Decision.CONDITIONAL:
            decision = AdaptationDecision.DO_NOT_LAUNCH if new.phase == MissionPhase.PLANNED else AdaptationDecision.RETURN_TO_BASE
            explanation.append("P4 CONDITIONAL (missing input/unresolved constraint); conservative decision applied until resolved.")
        else:
            # P4 GO
            needs_replan = any(c.type in {"target_moved", "wind_change", "depot_changed"} for c in material)
            if needs_replan:
                decision = AdaptationDecision.REPLAN
                explanation.append("P4 GO but route-affecting change detected; requesting P5 route regeneration.")
                # P5 regeneration (simple target polygon around target)
                d = 0.01
                poly = [[new.target_latitude - d, new.target_longitude - d], [new.target_latitude - d, new.target_longitude + d], [new.target_latitude + d, new.target_longitude + d], [new.target_latitude + d, new.target_longitude - d], [new.target_latitude - d, new.target_longitude - d]]
                plan = self.p5.plan(CoverageRequest(incident_id=new.incident_id, target_polygon=poly))
                route_regenerated = True
                p5_version = plan.plan_version
                explanation.append(f"P5 route regenerated: {plan.plan_version}, coverage {plan.coverage_pct:.2f}%.")
            else:
                decision = AdaptationDecision.CONTINUE
                explanation.append("P4 GO and no route-affecting change; continue mission.")

        # Safety invariant
        if decision == AdaptationDecision.CONTINUE and (selected_decision != Decision.GO or hard_fail):
            decision = AdaptationDecision.RETURN_TO_BASE if new.phase != MissionPhase.PLANNED else AdaptationDecision.DO_NOT_LAUNCH
            explanation.append("Safety invariant: continuation blocked because P4 is not GO or hard constraint failed.")

        return AdaptationEvent(
            timestamp_utc=_utc_now(),
            mission_id=new.mission_id,
            trigger_changes=changes,
            previous_state=prev.model_dump(),
            new_state=new.model_dump(),
            decision=decision,
            explanation=explanation,
            p4_decision=selected_decision.value,
            p5_plan_version=p5_version,
            route_regenerated=route_regenerated,
            mission_status=mission_status_value,
            simulation_status=simulation_status_value,
        )
