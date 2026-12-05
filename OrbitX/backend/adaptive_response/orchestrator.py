"""P03 orchestration adapter for P01 incidents and P02 forecast results."""
from __future__ import annotations

from typing import Any

from adaptive_response.event_processor import process_incident_update
from adaptive_response.state_manager import StateManager


def build_alert_state(
    incident: dict[str, Any],
    forecast_result: dict[str, Any] | None = None,
    geofence_result: dict[str, Any] | None = None,
    eti_result: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Combine upstream outputs into the compact state consumed by P03."""
    forecast_result = forecast_result or {}
    geofence_result = geofence_result or {}
    eti_result = eti_result or {}

    intersections = geofence_result.get("intersections", [])
    threatened_zone_ids = sorted({
        str(row.get("zone_id"))
        for row in intersections
        if row.get("intersects") and row.get("zone_id") is not None
    })

    state = dict(incident)
    state["incident_id"] = str(incident.get("incident_id") or "")
    state["threatened_zone_ids"] = threatened_zone_ids
    state["eti"] = eti_result
    state["forecast_status"] = forecast_result.get("status", "unavailable")
    state["forecast_generated_at_utc"] = forecast_result.get("generated_at_utc")
    # preserve real evidence/coords for UI and audit
    for k in ("latitude", "longitude", "acq_datetime_utc", "source", "frp_mean_mw", "observation_count", "positive_frp_median_mw", "start_time_utc", "end_time_utc"):
        if incident.get(k) is not None and state.get(k) is None:
            state[k] = incident.get(k)
    state["geofence_intersections"] = [
        {"zone_id": row.get("zone_id"), "zone_name": row.get("zone_name"), "zone_type": row.get("zone_type")}
        for row in intersections if row.get("intersects")
    ]
    return state


def process_update(
    incident: dict[str, Any],
    forecast_result: dict[str, Any] | None,
    geofence_result: dict[str, Any] | None,
    eti_result: dict[str, Any] | None,
    state_manager: StateManager,
    thresholds: dict[str, float] | None = None,
) -> dict[str, Any]:
    state = build_alert_state(incident, forecast_result, geofence_result, eti_result)
    return process_incident_update(state, state_manager, thresholds)
