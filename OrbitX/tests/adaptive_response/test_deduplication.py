from adaptive_response.deduplication import alert_fingerprint


def test_same_alert_has_same_fingerprint():
    a = {"alert_id": "A1", "incident_id": "I1", "trigger": "NEW",
         "severity": "MEDIUM", "created_at_utc": "time-1", "evidence": ["new"]}
    b = {"alert_id": "A2", "incident_id": "I1", "trigger": "NEW",
         "severity": "MEDIUM", "created_at_utc": "time-2", "evidence": ["new"]}
    assert alert_fingerprint(a) == alert_fingerprint(b)


def test_changed_evidence_changes_fingerprint():
    a = {"incident_id": "I1", "trigger": "THREAT", "evidence": ["Z1"]}
    b = {"incident_id": "I1", "trigger": "THREAT", "evidence": ["Z2"]}
    assert alert_fingerprint(a) != alert_fingerprint(b)
