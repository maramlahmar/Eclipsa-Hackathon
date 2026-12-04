"""Conservative Estimated Time to Impact (ETI) bounds from forecast horizons."""
from __future__ import annotations

from typing import Any


def estimate_eti(
    geofence_result: dict[str, Any],
    target_zone_id: str | None = None,
) -> dict[str, Any]:
    """Return a horizon interval, never an invented exact arrival time.

    If the first intersecting forecast is 3h and the 1h forecast did not
    intersect, the defensible output is the interval (1, 3] hours.
    """
    rows = geofence_result.get("intersections", [])
    if target_zone_id is not None:
        rows = [row for row in rows if row.get("zone_id") == target_zone_id]
    horizons = sorted({
        int(row["horizon_hours"])
        for row in rows
        if row.get("intersects") and row.get("horizon_hours") is not None
    })

    if not horizons:
        return {
            "eti_status": "unavailable",
            "eti_hours_min": None,
            "eti_hours_max": None,
            "reason": "No intersection was found in the supplied forecast horizons; this does not prove no later impact.",
        }

    first = horizons[0]
    lower_bound = {1: 0, 3: 1, 6: 3}.get(first)
    if lower_bound is None:
        return {
            "eti_status": "unavailable",
            "eti_hours_min": None,
            "eti_hours_max": None,
            "reason": "Unsupported forecast horizon; ETI interval cannot be derived.",
        }

    return {
        "eti_status": "bounded_interval",
        "eti_hours_min": lower_bound,
        "eti_hours_max": first,
        "target_zone_id": target_zone_id,
        "method": "first_intersecting_discrete_forecast_horizon",
        "reason": (
            "This is a coarse forecast-horizon interval, not an exact arrival time."
        ),
    }
