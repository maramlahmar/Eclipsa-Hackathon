"""Process one incoming incident state and persist P03 alerts."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from adaptive_response.alert_engine import evaluate_alerts
from adaptive_response.deduplication import alert_fingerprint
from adaptive_response.state_manager import StateManager


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def process_incident_update(
    current_state: dict[str, Any],
    state_manager: StateManager,
    thresholds: dict[str, float] | None = None,
) -> dict[str, Any]:
    incident_id = str(current_state.get("incident_id") or "")
    if not incident_id:
        raise ValueError("current_state must contain incident_id")

    previous = state_manager.get_incident_state(incident_id)
    candidate_alerts = evaluate_alerts(previous, current_state, thresholds)
    saved_alerts = []
    duplicates_suppressed = 0

    for alert in candidate_alerts:
        # attach real incident evidence for traceability (no fabricated values)
        alert.setdefault("incident", {
            "incident_id": incident_id,
            "latitude": current_state.get("latitude"),
            "longitude": current_state.get("longitude"),
            "acq_datetime_utc": current_state.get("acq_datetime_utc") or current_state.get("start_time_utc"),
            "source": current_state.get("source"),
            "observation_count": current_state.get("observation_count"),
            "frp_mean_mw": current_state.get("frp_mean_mw"),
        })
        for k in ("latitude", "longitude", "acq_datetime_utc", "source", "observation_count", "frp_mean_mw", "source_file"):
            if alert.get(k) is None and current_state.get(k) is not None:
                alert[k] = current_state.get(k)
        fingerprint = alert_fingerprint(alert)
        if state_manager.save_alert(alert, fingerprint):
            saved_alerts.append(alert)
        else:
            duplicates_suppressed += 1

    state_manager.save_incident_state(incident_id, current_state, _utc_now())
    return {
        "incident_id": incident_id,
        "previous_state_found": previous is not None,
        "alerts_created": saved_alerts,
        "alerts_created_count": len(saved_alerts),
        "duplicates_suppressed": duplicates_suppressed,
        "current_state_saved": True,
    }
