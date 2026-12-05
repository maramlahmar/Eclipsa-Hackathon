"""Wind vector, along-track and crosswind calculations for P04."""

from __future__ import annotations

import math
from typing import Iterable

from .schemas import WindComponent, WindCoverageStatus, WindSample

EARTH_RADIUS_KM = 6371.0088


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in km."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(min(1.0, math.sqrt(a)))


def bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Initial bearing from point 1 to point 2, degrees [0,360)."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dlambda = math.radians(lon2 - lon1)
    x = math.sin(dlambda) * math.cos(phi2)
    y = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(dlambda)
    b = math.degrees(math.atan2(x, y))
    return (b + 360.0) % 360.0


def _normalize_angle_deg(angle: float) -> float:
    return (angle + 360.0) % 360.0


def wind_components(
    travel_bearing_deg: float,
    wind: WindSample | None,
    cruise_airspeed_kmh: float,
) -> WindComponent:
    """Compute head/cross/tail wind relative to travel direction.

    Assumption: wind_bearing_deg is meteorological direction the wind comes FROM,
    clockwise from north. This matches the organizer wind grid field name and the
    PRD wind convention. If the source differs, callers must normalize before passing.
    """
    if wind is None:
        return WindComponent(
            coverage_status=WindCoverageStatus.MISSING,
            note="Wind sample missing; mission cannot be safely evaluated as GO.",
        )

    status = wind.coverage_status
    if status != WindCoverageStatus.OK or wind.wind_speed_kmh is None or wind.wind_bearing_deg is None:
        note = wind.note or "Wind unavailable or out of coverage."
        return WindComponent(
            wind_speed_kmh=wind.wind_speed_kmh,
            wind_bearing_deg=wind.wind_bearing_deg,
            coverage_status=status if status != WindCoverageStatus.OK else WindCoverageStatus.MISSING,
            note=note,
            source_file=wind.source_file,
            source_row_number=wind.source_row_number,
            grid_id=wind.grid_id,
            grid_latitude=wind.grid_latitude,
            grid_longitude=wind.grid_longitude,
            distance_km=wind.distance_km,
            source_kind=wind.source_kind,
            is_primary_source=wind.is_primary_source,
        )

    speed = float(wind.wind_speed_kmh)
    wind_from = float(wind.wind_bearing_deg)
    # Delta between wind-from direction and travel direction.
    # delta==0 => wind comes from directly ahead (headwind).
    delta = math.radians(_normalize_angle_deg(wind_from - travel_bearing_deg))
    headwind = speed * math.cos(delta)
    crosswind = abs(speed * math.sin(delta))
    tailwind = max(0.0, -headwind)
    headwind_only = max(0.0, headwind)
    ground_speed = cruise_airspeed_kmh - headwind
    # Do not allow negative/zero ground speed; caller will mark infeasible.
    effective = max(0.0, ground_speed)
    return WindComponent(
        wind_speed_kmh=speed,
        wind_bearing_deg=_normalize_angle_deg(wind_from),
        headwind_kmh=round(headwind_only, 3),
        crosswind_kmh=round(crosswind, 3),
        tailwind_kmh=round(tailwind, 3),
        ground_speed_kmh=round(ground_speed, 3),
        effective_travel_kmh=round(effective, 3),
        coverage_status=WindCoverageStatus.OK,
        note=wind.note,
        source_file=wind.source_file,
        source_row_number=wind.source_row_number,
        grid_id=wind.grid_id,
        grid_latitude=wind.grid_latitude,
        grid_longitude=wind.grid_longitude,
        distance_km=wind.distance_km,
        source_kind=wind.source_kind,
        is_primary_source=wind.is_primary_source,
    )
