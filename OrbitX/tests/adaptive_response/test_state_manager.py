from adaptive_response.state_manager import StateManager


def test_state_and_alert_persistence(tmp_path):
    manager = StateManager(tmp_path / "state.sqlite")
    manager.save_incident_state("I1", {"incident_id": "I1"}, "2026-12-04T10:00:00Z")
    assert manager.get_incident_state("I1")["incident_id"] == "I1"

    alert = {"alert_id": "A1", "incident_id": "I1", "trigger": "NEW"}
    assert manager.save_alert(alert, "fingerprint-1") is True
    assert manager.save_alert(alert, "fingerprint-1") is False
    assert manager.acknowledge_alert("A1") is True
    assert manager.list_alerts("I1")[0]["acknowledged"] is True
