from adaptive_response.alert_engine import evaluate_alerts


def test_new_trigger():
    alerts = evaluate_alerts(None, {"incident_id": "I1"})
    assert [a["trigger"] for a in alerts] == ["NEW"]


def test_escalation_by_frp():
    previous = {"incident_id": "I1", "frp_mean_mw": 10, "severity": "MEDIUM"}
    current = {"incident_id": "I1", "frp_mean_mw": 14, "severity": "MEDIUM"}
    alerts = evaluate_alerts(previous, current)
    assert any(a["trigger"] == "ESCALATION" for a in alerts)


def test_expansion_trigger():
    previous = {"incident_id": "I1", "footprint_area_km2": 1.0}
    current = {"incident_id": "I1", "footprint_area_km2": 1.3}
    alerts = evaluate_alerts(previous, current)
    assert any(a["trigger"] == "EXPANSION" for a in alerts)


def test_threat_trigger_only_for_new_zone():
    previous = {"incident_id": "I1", "threatened_zone_ids": ["Z1"]}
    current = {"incident_id": "I1", "threatened_zone_ids": ["Z1", "Z2"]}
    alerts = evaluate_alerts(previous, current)
    threat = next(a for a in alerts if a["trigger"] == "THREAT")
    assert threat["affected_zone_ids"] == ["Z2"]


def test_urgent_requires_defensible_eti():
    previous = {"incident_id": "I1", "eti": {"eti_status": "bounded_interval", "eti_hours_max": 3}}
    current = {"incident_id": "I1", "eti": {"eti_status": "bounded_interval", "eti_hours_max": 1}}
    alerts = evaluate_alerts(previous, current)
    assert any(a["trigger"] == "URGENT" for a in alerts)

    unavailable = evaluate_alerts(
        previous,
        {"incident_id": "I1", "eti": {"eti_status": "unavailable", "eti_hours_max": None}},
    )
    assert not any(a["trigger"] == "URGENT" for a in unavailable)


def test_first_update_can_raise_threat_and_urgent():
    current = {
        "incident_id": "I2",
        "threatened_zone_ids": ["Z9"],
        "eti": {"eti_status": "bounded_interval", "eti_hours_max": 1},
    }
    triggers = {a["trigger"] for a in evaluate_alerts(None, current)}
    assert {"NEW", "THREAT", "URGENT"}.issubset(triggers)
