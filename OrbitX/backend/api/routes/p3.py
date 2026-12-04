from fastapi import APIRouter

router = APIRouter()

@router.get("/alerts")
def alerts():
    # Contract-shaped mock until P3 module is pushed.
    return {
        "status": "mock",
        "module": "P3 AlertBrain",
        "items": [
            {"alert_id": "ALT-DEMO-001", "incident_id": "INC-DEMO-001", "alert_type": "ESCALATION", "priority": "High", "timestamp_utc": None, "trigger_reason": "Repeated detections across two overpasses (demo)", "evidence": {"detection_count": 11}, "previous_state": "Monitoring", "new_state": "Persistent"},
            {"alert_id": "ALT-DEMO-002", "incident_id": "INC-DEMO-001", "alert_type": "THREAT", "priority": "Critical", "timestamp_utc": None, "trigger_reason": "Illustrative geofence intersection (demo)", "evidence": {"geofence": "demo-zone-1"}, "previous_state": "No intersection", "new_state": "Threatened zone"},
        ],
        "source": "mock_pending_p3",
    }
