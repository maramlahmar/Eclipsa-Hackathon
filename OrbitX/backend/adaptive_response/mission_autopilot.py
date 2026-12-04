"""P06 Mission Autopilot: rule-based monitoring and adaptation."""

from __future__ import annotations

from datetime import datetime, timezone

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

    def assess(self, prev: MissionState, new: MissionState, inspection_duration_min: float = 10.0) -> AdaptationEvent:
        changes = self.detect_changes(prev, new)
        explanation: list[str] = []
        route_regenerated = False
        p5_version = None

        # If no material change (except info), continue
        material = [c for c in changes if c.severity in {"warning", "critical"}]
        if not material:
            explanation.append("No material change detected; continue mission.")
            return AdaptationEvent(
                timestamp_utc=_utc_now(),
                mission_id=new.mission_id,
                trigger_changes=changes,
                previous_state=prev.model_dump(),
                new_state=new.model_dump(),
                decision=AdaptationDecision.CONTINUE,
                explanation=explanation,
                route_regenerated=False,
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
        )
