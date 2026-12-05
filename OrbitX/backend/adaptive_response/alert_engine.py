"""Rule-based P03 alert trigger evaluation.

Threshold defaults are prototype settings, not calibrated operational thresholds.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


DEFAULT_THRESHOLDS = {
    "frp_increase_ratio": 0.25,
    "footprint_expansion_ratio": 0.20,
    "urgent_eti_hours": 1.0,
}

SEVERITY_RANK = {"LOW": 1, "MEDIUM": 2, "HIGH": 3, "CRITICAL": 4}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _severity(value: Any, fallback: str = "MEDIUM") -> str:
    normalized = str(value or fallback).upper()
    return normalized if normalized in SEVERITY_RANK else fallback


def _make_alert(
    incident_id: str,
    trigger: str,
    severity: str,
    evidence: list[str],
    explanation: str,
    current: dict[str, Any],
    affected_zone_ids: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "alert_id": f"ALT-{uuid4().hex[:12].upper()}",
        "incident_id": incident_id,
        "trigger": trigger,
        "severity": _severity(severity),
        "created_at_utc": _utc_now(),
        "evidence": evidence,
        "explanation": explanation,
        "affected_zone_ids": sorted(
            affected_zone_ids if affected_zone_ids is not None
            else current.get("threatened_zone_ids", [])
        ),
        "eti": current.get("eti"),
        "status": "NEW",
        "is_simulated": bool(current.get("is_simulated", False)),
    }


def evaluate_alerts(
    previous: dict[str, Any] | None,
    current: dict[str, Any],
    thresholds: dict[str, float] | None = None,
) -> list[dict[str, Any]]:
    """Evaluate NEW, ESCALATION, EXPANSION, THREAT and URGENT triggers."""
    config = {**DEFAULT_THRESHOLDS, **(thresholds or {})}
    incident_id = str(current.get("incident_id") or "")
    if not incident_id:
        raise ValueError("current state must contain incident_id")

    alerts: list[dict[str, Any]] = []
    current_severity_raw = current.get("severity") or current.get("risk_level")
    current_severity = _severity(current_severity_raw)

    if previous is None:
        alerts.append(_make_alert(
            incident_id, "NEW", current_severity,
            ["A candidate incident has been received for the first time."],
            "A new candidate incident was created.", current,
        ))

    # ESCALATION and EXPANSION require a previous state for comparison.
    if previous is not None:
        previous_severity_raw = previous.get("severity") or previous.get("risk_level")
        if previous_severity_raw is not None and current_severity_raw is not None:
            old_severity = _severity(previous_severity_raw)
            if SEVERITY_RANK[current_severity] > SEVERITY_RANK[old_severity]:
                alerts.append(_make_alert(
                    incident_id, "ESCALATION", current_severity,
                    [f"Severity changed from {old_severity} to {current_severity}."],
                    "The incident severity increased.", current,
                ))

        old_frp = previous.get("frp_mean_mw")
        new_frp = current.get("frp_mean_mw")
        if old_frp is not None and new_frp is not None:
            old_frp, new_frp = float(old_frp), float(new_frp)
            if old_frp > 0 and new_frp >= old_frp * (1 + config["frp_increase_ratio"]):
                alerts.append(_make_alert(
                    incident_id, "ESCALATION", current_severity,
                    [f"Mean FRP increased from {old_frp:.3f} MW to {new_frp:.3f} MW."],
                    "Configured thermal-activity increase threshold was crossed.", current,
                ))

        old_area = previous.get("footprint_area_km2")
        new_area = current.get("footprint_area_km2")
        if old_area is not None and new_area is not None:
            old_area, new_area = float(old_area), float(new_area)
            if old_area > 0 and new_area >= old_area * (1 + config["footprint_expansion_ratio"]):
                alerts.append(_make_alert(
                    incident_id, "EXPANSION", current_severity,
                    [f"Footprint area increased from {old_area:.4f} to {new_area:.4f} km²."],
                    "Configured geographic-expansion threshold was crossed.", current,
                ))

    # A first update can already threaten a zone; compare against an empty set.
    old_zones = set((previous or {}).get("threatened_zone_ids") or [])
    new_zones = set(current.get("threatened_zone_ids") or [])
    added_zones = sorted(new_zones - old_zones)
    if added_zones:
        alerts.append(_make_alert(
            incident_id, "THREAT", "HIGH",
            [f"New projected geofence intersection: {zone_id}." for zone_id in added_zones],
            "Projected spread intersects one or more geofences not previously intersected (based on available forecast/geofence geometry).",
            current, affected_zone_ids=added_zones,
        ))

    # URGENT is only evaluated when ETI is explicitly bounded/defensible.
    old_eti = (previous or {}).get("eti") or {}
    new_eti = current.get("eti") or {}
    if new_eti.get("eti_status") == "bounded_interval":
        new_max = new_eti.get("eti_hours_max")
        old_max = old_eti.get("eti_hours_max")
        if new_max is not None and float(new_max) <= config["urgent_eti_hours"]:
            crossed = old_max is None or float(old_max) > config["urgent_eti_hours"]
            if crossed:
                alerts.append(_make_alert(
                    incident_id, "URGENT", "CRITICAL",
                    [f"Defensible ETI upper bound is {new_max} hour(s)."],
                    "The configured urgent ETI threshold was crossed.", current,
                ))

    return alerts
