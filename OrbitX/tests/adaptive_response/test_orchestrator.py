from adaptive_response.orchestrator import build_alert_state, process_update
from adaptive_response.state_manager import StateManager


def test_build_state_extracts_threatened_zones():
    state = build_alert_state(
        {"incident_id": "I1"},
        {"status": "generated"},
        {"intersections": [{"zone_id": "Z1", "intersects": True}]},
        {"eti_status": "bounded_interval", "eti_hours_max": 3},
    )
    assert state["threatened_zone_ids"] == ["Z1"]
    assert state["eti"]["eti_status"] == "bounded_interval"


def test_orchestrator_creates_threat_alert(tmp_path):
    manager = StateManager(tmp_path / "state.sqlite")
    result = process_update(
        {"incident_id": "I1", "severity": "HIGH"},
        {"status": "generated"},
        {"intersections": [{"zone_id": "Z1", "intersects": True}]},
        {"eti_status": "unavailable"},
        manager,
    )
    assert any(a["trigger"] == "NEW" for a in result["alerts_created"])
