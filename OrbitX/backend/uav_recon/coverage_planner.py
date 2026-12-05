"""Boustrophedon coverage path and metrics for P05 SmartSweep."""

from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime, timezone

from pyproj import Transformer
from shapely import transform as shp_transform
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

from .schemas import CoveragePlan, CoverageRequest, RouteWaypoint


def _utm_epsg_for_latlon(lat: float, lon: float) -> int:
    zone = int((lon + 180) // 6) + 1
    return (32600 + zone) if lat >= 0 else (32700 + zone)


def _to_projected_polygon(coords_latlon: list[list[float]]) -> tuple[Polygon, Transformer, Transformer]:
    if len(coords_latlon) < 3:
        raise ValueError("target_polygon must have at least 3 points")
    pts = [(float(lon), float(lat)) for lat, lon in coords_latlon]
    if pts[0] != pts[-1]:
        pts.append(pts[0])
    poly_wgs = Polygon(pts)
    if not poly_wgs.is_valid:
        poly_wgs = poly_wgs.buffer(0)
    if poly_wgs.is_empty:
        raise ValueError("target_polygon is empty or invalid")
    c = poly_wgs.centroid
    epsg = _utm_epsg_for_latlon(c.y, c.x)
    to_m = Transformer.from_crs("EPSG:4326", f"EPSG:{epsg}", always_xy=True)
    to_wgs = Transformer.from_crs(f"EPSG:{epsg}", "EPSG:4326", always_xy=True)
    poly_m = shp_transform(poly_wgs, to_m.transform, interleaved=False)
    if not poly_m.is_valid:
        poly_m = poly_m.buffer(0)
    return poly_m, to_m, to_wgs


def plan_coverage(req: CoverageRequest) -> CoveragePlan:
    poly_m, _, to_wgs = _to_projected_polygon(req.target_polygon)
    spacing = req.sensor_swath_m * (1.0 - req.overlap)
    if spacing <= 0:
        raise ValueError("route spacing must be > 0")

    minx, miny, maxx, maxy = poly_m.bounds
    width = maxx - minx
    height = maxy - miny
    # Sweep along longer axis for fewer turns.
    sweep_along_x = height >= width

    lines = []
    if sweep_along_x:
        y = miny + spacing / 2.0
        direction = 1
        while y <= maxy:
            line = LineString([(minx - spacing, y), (maxx + spacing, y)])
            clipped = line.intersection(poly_m)
            segments = []
            if clipped.is_empty:
                pass
            elif clipped.geom_type == "LineString":
                segments = [clipped]
            elif clipped.geom_type == "MultiLineString":
                segments = list(clipped.geoms)
            for seg in segments:
                coords = list(seg.coords)
                if len(coords) < 2:
                    continue
                if direction < 0:
                    coords = list(reversed(coords))
                lines.append(LineString(coords))
                direction *= -1
            y += spacing
    else:
        x = minx + spacing / 2.0
        direction = 1
        while x <= maxx:
            line = LineString([(x, miny - spacing), (x, maxy + spacing)])
            clipped = line.intersection(poly_m)
            segments = []
            if clipped.is_empty:
                pass
            elif clipped.geom_type == "LineString":
                segments = [clipped]
            elif clipped.geom_type == "MultiLineString":
                segments = list(clipped.geoms)
            for seg in segments:
                coords = list(seg.coords)
                if len(coords) < 2:
                    continue
                if direction < 0:
                    coords = list(reversed(coords))
                lines.append(LineString(coords))
                direction *= -1
            x += spacing

    # Build route waypoints
    route: list[RouteWaypoint] = []
    seq = 0

    def add_pt(x: float, y: float, kind: str):
        nonlocal seq
        lon, lat = to_wgs.transform(x, y)
        route.append(RouteWaypoint(seq=seq, latitude=round(lat, 7), longitude=round(lon, 7), kind=kind))  # type: ignore[arg-type]
        seq += 1

    if req.start_latitude is not None and req.start_longitude is not None:
        # just record as transit start; no projection needed for inclusion
        route.append(RouteWaypoint(seq=seq, latitude=req.start_latitude, longitude=req.start_longitude, kind="transit"))
        seq += 1

    for idx, line in enumerate(lines):
        coords = list(line.coords)
        for j, (x, y) in enumerate(coords):
            kind = "scan"
            if j == 0 and idx > 0:
                kind = "turn"
            add_pt(x, y, kind)

    # Coverage estimate: buffer route lines by half swath
    if lines:
        route_m = unary_union(lines)
        covered = route_m.buffer(req.sensor_swath_m / 2.0).intersection(poly_m)
    else:
        covered = Polygon()
    target_area = max(0.0, poly_m.area)
    covered_area = max(0.0, covered.area)
    uncovered = max(0.0, target_area - covered_area)
    coverage_pct = (covered_area / target_area * 100.0) if target_area > 0 else 0.0

    route_length_m = sum(line.length for line in lines)
    est_duration_min = (route_length_m / 1000.0) / req.cruise_speed_kmh * 60.0 if req.cruise_speed_kmh > 0 else 0.0

    mission_id = (
        "MISSION-"
        + str(req.incident_id).replace("/", "_")
        + "-"
        + hashlib.sha256(
            json.dumps(
                {
                    "incident_id": req.incident_id,
                    "polygon": req.target_polygon,
                    "sensor_swath_m": req.sensor_swath_m,
                    "overlap": req.overlap,
                    "cruise_speed_kmh": req.cruise_speed_kmh,
                    "altitude_m": req.altitude_m,
                },
                sort_keys=True,
                default=str,
            ).encode("utf-8")
        ).hexdigest()[:10].upper()
    )

    return CoveragePlan(
        mission_id=mission_id,
        generated_at_utc=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        incident_id=req.incident_id,
        sensor_swath_m=req.sensor_swath_m,
        overlap=req.overlap,
        route_spacing_m=round(spacing, 3),
        target_area_m2=round(target_area, 3),
        covered_area_m2=round(min(covered_area, target_area), 3),
        coverage_pct=round(min(100.0, max(0.0, coverage_pct)), 3),
        uncovered_area_m2=round(min(uncovered, target_area), 3),
        route=route,
        route_length_m=round(route_length_m, 3),
        estimated_duration_min=round(est_duration_min, 3),
        assumptions=[
            "Boustrophedon sweep generated in local projected CRS derived from polygon centroid.",
            "Coverage estimated by buffering route centerline by half sensor swath and intersecting with target polygon.",
            "Deterministic for same inputs and configuration.",
        ],
        limitations=[
            "Simulation/planning output only; not a live UAV control command.",
            "Does not account for obstacles, no-fly zones, terrain elevation, or wind drift unless modeled separately.",
        ],
    )
