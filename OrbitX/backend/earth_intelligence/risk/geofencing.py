"""Intersect P02 forecast geometries with the supplied demo geofences."""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from shapely.geometry import Point, mapping, shape
from shapely.ops import nearest_points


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


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371008.8
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a)) / 1000.0


def classify_geofence_association(
    incident: dict[str, Any],
    geojson_path: str | Path,
    forecast_result: dict[str, Any] | None = None,
    nearby_km: float = 25.0,
    potential_km: float = 10.0,
) -> dict[str, Any]:
    """Compute real spatial association between an incident and demo geofences."""
    lat = incident.get("latitude")
    lon = incident.get("longitude")
    if lat is None or lon is None:
        return {"status": "missing_incident_coordinates", "items": []}
    lat = float(lat); lon = float(lon)
    pt = Point(lon, lat)
    bbox = incident.get("bbox") or {}
    sample_points: list[tuple[float, float, str]] = [(lat, lon, "incident_centroid")]
    if bbox.get("min_latitude") is not None:
        min_la, max_la = float(bbox["min_latitude"]), float(bbox["max_latitude"])
        min_lo, max_lo = float(bbox["min_longitude"]), float(bbox["max_longitude"])
        for la, lo, name in [(min_la,min_lo,"bbox_sw"),(min_la,max_lo,"bbox_se"),(max_la,min_lo,"bbox_nw"),(max_la,max_lo,"bbox_ne"),(min_la,(min_lo+max_lo)/2,"bbox_s"),(max_la,(min_lo+max_lo)/2,"bbox_n"),((min_la+max_la)/2,min_lo,"bbox_w"),((min_la+max_la)/2,max_lo,"bbox_e")]:
            sample_points.append((la, lo, name))

    forecast_geoms = []
    for fc in (forecast_result or {}).get("forecasts", []) or []:
        geom = fc.get("geometry")
        if not geom:
            continue
        try:
            forecast_geoms.append({"horizon_hours": fc.get("horizon_hours"), "geometry": shape(geom)})
        except Exception:
            continue

    zones = load_geofences(geojson_path)
    items = []
    for zone in zones:
        props = zone["properties"]
        geom = zone["geometry"]
        nearest_on_poly, _ = nearest_points(geom, pt)
        dist_centroid_km = _haversine_km(lat, lon, float(nearest_on_poly.y), float(nearest_on_poly.x))
        inside_centroid = bool(geom.contains(pt) or geom.touches(pt))
        if inside_centroid:
            dist_centroid_km = 0.0
        min_dist_km = dist_centroid_km
        min_ref = "incident_centroid"
        for sla, slo, name in sample_points:
            sp = Point(slo, sla)
            npoly, _ = nearest_points(geom, sp)
            d = 0.0 if (geom.contains(sp) or geom.touches(sp)) else _haversine_km(sla, slo, float(npoly.y), float(npoly.x))
            if d < min_dist_km:
                min_dist_km = d
                min_ref = name
        forecast_hits = []
        for fg in forecast_geoms:
            try:
                if fg["geometry"].intersects(geom):
                    forecast_hits.append(int(fg["horizon_hours"]) if fg.get("horizon_hours") is not None else None)
            except Exception:
                pass
        intersects_forecast = len(forecast_hits) > 0
        intersects_incident_extent = bool(min_dist_km == 0.0)

        if intersects_forecast or intersects_incident_extent:
            classification = "FORECAST_INTERSECTION" if intersects_forecast else "POTENTIALLY_AFFECTED"
            why = "Actual P2 forecast polygon intersects geofence geometry." if intersects_forecast else "Incident extent intersects geofence geometry."
        elif min_dist_km <= potential_km:
            classification = "POTENTIALLY_AFFECTED"
            why = f"Nearest incident extent is {min_dist_km:.2f} km from geofence boundary (<= {potential_km:.0f} km buffer). No forecast intersection evidence."
        elif min_dist_km <= nearby_km:
            classification = "NEARBY"
            why = f"Nearest incident extent is {min_dist_km:.2f} km from geofence boundary (<= {nearby_km:.0f} km). No forecast intersection evidence."
        else:
            classification = "NOT_CURRENTLY_THREATENED"
            why = f"Nearest incident extent is {min_dist_km:.2f} km from geofence boundary (> {nearby_km:.0f} km). No forecast intersection evidence."

        items.append({
            "zone_id": props.get("zone_id"),
            "name": props.get("name"),
            "category": props.get("category"),
            "priority": props.get("priority"),
            "classification": classification,
            "why": why,
            "distance_km": round(min_dist_km, 3),
            "distance_reference": min_ref,
            "distance_centroid_km": round(dist_centroid_km, 3),
            "intersects_incident_extent": intersects_incident_extent,
            "intersects_forecast": intersects_forecast,
            "forecast_horizons_intersected": sorted([h for h in forecast_hits if h is not None]),
            "evidence": {
                "incident_id": incident.get("incident_id"),
                "incident_centroid": {"latitude": lat, "longitude": lon},
                "incident_observation_count": incident.get("observation_count"),
                "geofence_source": str(geojson_path),
                "forecast_available": bool(forecast_geoms),
            },
        })

    items.sort(key=lambda x: (0 if x["classification"] in ("FORECAST_INTERSECTION","POTENTIALLY_AFFECTED") else 1, x["distance_km"]))
    return {
        "status": "ok",
        "incident_id": incident.get("incident_id"),
        "incident_centroid": {"latitude": lat, "longitude": lon},
        "observation_count": incident.get("observation_count"),
        "coverage_note": "Only the four organizer-provided demonstration geofences are evaluated. Distances use real coordinates/geometries; no invented coordinates.",
        "items": items,
    }
