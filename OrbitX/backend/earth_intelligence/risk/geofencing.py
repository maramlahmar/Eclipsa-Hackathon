"""Intersect P02 forecast geometries with the supplied demo geofences."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from shapely.geometry import mapping, shape


def load_geofences(geojson_path: str | Path) -> list[dict[str, Any]]:
    path = Path(geojson_path)
    if not path.exists():
        raise FileNotFoundError(f"Geofence file not found: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("type") != "FeatureCollection":
        raise ValueError("Geofence input must be a GeoJSON FeatureCollection.")

    zones = []
    for feature in data.get("features", []):
        props = feature.get("properties") or {}
        if props.get("is_valid", True) is False:
            continue
        geometry = feature.get("geometry")
        if not geometry:
            continue
        geom = shape(geometry)
        if geom.is_empty or not geom.is_valid:
            continue
        zones.append({"properties": props, "geometry": geom})
    return zones


def intersect_forecasts_with_geofences(
    forecast_result: dict[str, Any],
    geojson_path: str | Path,
) -> dict[str, Any]:
    """Return intersections for each forecast horizon; no national coverage claim."""
    zones = load_geofences(geojson_path)
    intersections = []

    for forecast in forecast_result.get("forecasts", []):
        forecast_geometry = forecast.get("geometry")
        if not forecast_geometry:
            continue
        hazard = shape(forecast_geometry)
        for zone in zones:
            zone_geom = zone["geometry"]
            if not hazard.intersects(zone_geom):
                continue
            overlap = hazard.intersection(zone_geom)
            props = zone["properties"]
            intersections.append({
                "zone_id": props.get("zone_id"),
                "name": props.get("name"),
                "category": props.get("category"),
                "priority": props.get("priority"),
                "verification_status": props.get(
                    "verification_status", "unknown"
                ),
                "horizon_hours": int(forecast["horizon_hours"]),
                "intersects": True,
                "intersection_geometry": mapping(overlap),
            })

    return {
        "incident_id": forecast_result.get("incident_id"),
        "geofence_source": str(geojson_path),
        "coverage_note": "Only the four organizer-provided demonstration geofences are evaluated.",
        "intersections": intersections,
    }
