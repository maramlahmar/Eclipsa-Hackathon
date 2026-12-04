from adaptive_response.event_processor import process_incident_update
from adaptive_response.state_manager import StateManager


def test_repeated_unchanged_update_does_not_duplicate_new_alert(tmp_path):
    manager = StateManager(tmp_path / "state.sqlite")
    state = {"incident_id": "I1", "severity": "MEDIUM"}
    first = process_incident_update(state, manager)
    second = process_incident_update(state, manager)
    assert first["alerts_created_count"] == 1
    assert second["alerts_created_count"] == 0
    assert len(manager.list_alerts("I1")) == 1
