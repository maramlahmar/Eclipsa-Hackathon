from types import SimpleNamespace

from backend.adaptive_response import AdaptationDecision, MissionAutopilot, MissionPhase, MissionState
from backend.uav_recon import CoveragePlan, Decision


class FakeP4:
    def __init__(self, decision=Decision.GO):
        self.decision = decision

    def evaluate(self, request):
        return SimpleNamespace(selected_decision=self.decision, decision_reasons=["ok"], depots_evaluated=[])


class FakeP5:
    def plan(self, request):
        return CoveragePlan(
            generated_at_utc="2026-01-01T00:00:00Z",
            incident_id=request.incident_id,
            sensor_swath_m=450.0,
            overlap=0.2,
            route_spacing_m=360.0,
            target_area_m2=1000.0,
            covered_area_m2=900.0,
            coverage_pct=90.0,
            uncovered_area_m2=100.0,
            route=[],
            route_length_m=1000.0,
            estimated_duration_min=1.0,
        )


def _state(**kw):
    base = dict(
        mission_id="M1",
        incident_id="INC1",
        phase=MissionPhase.IN_FLIGHT,
        depot_id="DEPOT-TIZI",
        target_latitude=36.75,
        target_longitude=4.5,
        battery_pct=80.0,
        wind_speed_kmh=10.0,
        wind_bearing_deg=90.0,
        wind_coverage_status="ok",
    )
    base.update(kw)
    return MissionState(**base)


def test_no_material_change_continues_when_p4_go():
    ap = MissionAutopilot(p4=FakeP4(), p5=FakeP5())
    ev = ap.assess(_state(), _state(battery_pct=79.0), mission_context={"p4_decision": "GO"})
    assert ev.decision == AdaptationDecision.CONTINUE
    assert "P4 feasibility is GO" in " ".join(ev.explanation)


def test_no_material_change_p4_no_go_does_not_continue():
    ap = MissionAutopilot(p4=FakeP4(), p5=FakeP5())
    ev = ap.assess(_state(phase=MissionPhase.PLANNED), _state(phase=MissionPhase.PLANNED, battery_pct=79.0), mission_context={"p4_decision": "NO_GO", "p4_reasons": ["Wind exceeds limit"]})
    assert ev.decision == AdaptationDecision.DO_NOT_LAUNCH
    assert ev.p4_decision == "NO_GO"
    assert any("NO-GO" in x or "NO_GO" in x for x in ev.explanation)


def test_no_material_change_missing_p4_is_conservative():
    ap = MissionAutopilot(p4=FakeP4(), p5=FakeP5())
    ev = ap.assess(_state(), _state(battery_pct=79.0))
    assert ev.decision == AdaptationDecision.DO_NOT_LAUNCH
    assert any("unavailable" in x.lower() for x in ev.explanation)


def test_target_moved_with_go_replans():
    ap = MissionAutopilot(p4=FakeP4(Decision.GO), p5=FakeP5())
    ev = ap.assess(_state(), _state(target_latitude=36.76))
    assert ev.decision == AdaptationDecision.REPLAN
    assert ev.route_regenerated is True
    assert ev.p4_decision == "GO"


def test_p4_no_go_returns_or_aborts():
    ap = MissionAutopilot(p4=FakeP4(Decision.NO_GO), p5=FakeP5())
    ev = ap.assess(_state(phase=MissionPhase.IN_FLIGHT), _state(phase=MissionPhase.IN_FLIGHT, wind_speed_kmh=50.0))
    assert ev.decision == AdaptationDecision.RETURN_TO_BASE
    ev2 = ap.assess(_state(phase=MissionPhase.PLANNED), _state(phase=MissionPhase.PLANNED, wind_speed_kmh=50.0))
    assert ev2.decision == AdaptationDecision.DO_NOT_LAUNCH
