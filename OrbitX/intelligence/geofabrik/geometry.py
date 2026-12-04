"""Geometry validation and optional Algeria spatial filtering."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from shapely import force_2d, make_valid, unary_union
from shapely.geometry import GeometryCollection, MultiPolygon, Polygon, box
from shapely.geometry.base import BaseGeometry

from .categories import normalise_geometry_family
from .settings import ALGERIA_BBOX


SUPPORTED_GEOMETRY_TYPES = frozenset(
    {
        "Point",
        "MultiPoint",
        "LineString",
        "MultiLineString",
        "Polygon",
        "MultiPolygon",
    }
)

_POLYGON_PARTS = frozenset({"Polygon", "MultiPolygon"})


def algeria_box() -> Polygon:
    """Return the supplied Algeria bounding box as a WGS84 Shapely polygon."""

    return box(
        ALGERIA_BBOX.min_lon,
        ALGERIA_BBOX.min_lat,
        ALGERIA_BBOX.max_lon,
        ALGERIA_BBOX.max_lat,
    )


def is_finite_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def geometry_family(geometry: BaseGeometry) -> str | None:
    return normalise_geometry_family(geometry.geom_type)


def coordinate_ranges_valid(geometry: BaseGeometry) -> tuple[bool, list[str]]:
    """Check that every coordinate is finite and inside WGS84 lon/lat ranges."""

    errors: list[str] = []
    if geometry.is_empty:
        return False, ["geometry is empty"]

    try:
        bounds = geometry.bounds
        min_x, min_y, max_x, max_y = (float(value) for value in bounds)
    except (TypeError, ValueError):
        return False, ["geometry bounds are not numeric"]

    for label, value in (
        ("min longitude", min_x),
        ("max longitude", max_x),
        ("min latitude", min_y),
        ("max latitude", max_y),
    ):
        if not math.isfinite(value):
            errors.append(f"{label} is not finite")
    if min_x < -180.0 or max_x > 180.0:
        errors.append("longitude outside [-180, 180]")
    if min_y < -90.0 or max_y > 90.0:
        errors.append("latitude outside [-90, 90]")
    if min_x > max_x or min_y > max_y:
        errors.append("geometry bounds are inverted")
    return not errors, errors


def _extract_supported_parts(geometry: BaseGeometry) -> BaseGeometry | None:
    """Reduce a invalid-repair GeometryCollection to supported dimensions."""

    if not isinstance(geometry, GeometryCollection):
        return geometry
    for geometry_type in ("MultiPolygon", "Polygon", "MultiLineString", "LineString", "MultiPoint", "Point"):
        parts = [part for part in geometry.geoms if part.geom_type == geometry_type]
        if parts:
            return unary_union(parts)
    return None


@dataclass(frozen=True, slots=True)
class GeometryValidation:
    """Result of validating and optionally repairing one geometry."""

    is_valid: bool
    geometry: BaseGeometry | None
    family: str | None
    errors: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    repaired: bool = False

    @property
    def geometry_type(self) -> str | None:
        return self.geometry.geom_type if self.geometry is not None else None


def validate_geometry(
    geometry: BaseGeometry | None,
    *,
    repair: bool = True,
) -> GeometryValidation:
    """Validate a geometry, preserving its original type and dimensions.

    Invalid geometries are repaired with Shapely's ``make_valid`` when possible.
    A repair is recorded explicitly in metadata; it is never silent.  Features
    that remain unsupported or have out-of-range coordinates are excluded.
    """

    if geometry is None:
        return GeometryValidation(False, None, None, ("missing geometry",))
    if geometry.is_empty:
        return GeometryValidation(False, None, None, ("empty geometry",))

    working = force_2d(geometry)
    errors: list[str] = []
    warnings: list[str] = []
    repaired = False

    if working.geom_type not in SUPPORTED_GEOMETRY_TYPES:
        return GeometryValidation(
            False,
            None,
            None,
            (f"unsupported geometry type: {working.geom_type}",),
        )

    valid_coordinates, coordinate_errors = coordinate_ranges_valid(working)
    if not valid_coordinates:
        return GeometryValidation(
            False,
            None,
            geometry_family(working),
            tuple(coordinate_errors),
        )

    if not working.is_valid:
        if not repair:
            return GeometryValidation(
                False,
                None,
                geometry_family(working),
                (f"invalid geometry: {working.is_valid_reason}",),
            )
        repaired_geometry = _extract_supported_parts(make_valid(working))
        if repaired_geometry is None or repaired_geometry.is_empty:
            return GeometryValidation(
                False,
                None,
                geometry_family(working),
                (f"invalid geometry could not be repaired: {working.is_valid_reason}",),
            )
        repaired_geometry = force_2d(repaired_geometry)
        valid_coordinates, coordinate_errors = coordinate_ranges_valid(
            repaired_geometry
        )
        if not valid_coordinates:
            return GeometryValidation(
                False,
                None,
                geometry_family(working),
                tuple(coordinate_errors),
            )
        if not repaired_geometry.is_valid:
            return GeometryValidation(
                False,
                None,
                geometry_family(working),
                (f"repaired geometry is still invalid: {repaired_geometry.is_valid_reason}",),
            )
        if repaired_geometry.geom_type not in SUPPORTED_GEOMETRY_TYPES:
            return GeometryValidation(
                False,
                None,
                geometry_family(working),
                (f"repaired geometry type is unsupported: {repaired_geometry.geom_type}",),
            )
        working = repaired_geometry
        repaired = True
        warnings.append("geometry repaired with shapely.make_valid")

    if working.geom_type in _POLYGON_PARTS and working.area <= 0:
        errors.append("polygon has zero area")
    if working.geom_type in {"LineString", "MultiLineString"} and working.length <= 0:
        errors.append("line has zero length")

    if errors:
        return GeometryValidation(
            False,
            None,
            geometry_family(working),
            tuple(errors),
            tuple(warnings),
            repaired,
        )

    return GeometryValidation(
        True,
        working,
        geometry_family(working),
        (),
        tuple(warnings),
        repaired,
    )


def intersects_algeria(geometry: BaseGeometry) -> bool:
    """Return True when a valid geometry intersects the supplied bbox."""

    return bool(geometry.intersects(algeria_box()))


def bounds_intersect_algeria(bounds: tuple[float, float, float, float]) -> bool:
    return bool(box(*bounds).intersects(algeria_box()))


def bounds_contain_algeria_bbox(
    bounds: tuple[float, float, float, float],
    *,
    tolerance: float = 0.02,
) -> bool:
    """Return True when source bounds contain the supplied Algeria bbox.

    A true result is bbox coverage only.  It is not proof of complete OSM
    coverage or exact national-boundary coverage.
    """

    min_x, min_y, max_x, max_y = bounds
    return (
        min_x <= ALGERIA_BBOX.min_lon + tolerance
        and min_y <= ALGERIA_BBOX.min_lat + tolerance
        and max_x >= ALGERIA_BBOX.max_lon - tolerance
        and max_y >= ALGERIA_BBOX.max_lat - tolerance
    )


def empty_polygon() -> MultiPolygon:
    """Typed empty polygon useful for deterministic test fixtures."""

    return MultiPolygon()


__all__ = [
    "GeometryValidation",
    "SUPPORTED_GEOMETRY_TYPES",
    "algeria_box",
    "bounds_contain_algeria_bbox",
    "bounds_intersect_algeria",
    "coordinate_ranges_valid",
    "geometry_family",
    "intersects_algeria",
    "is_finite_number",
    "validate_geometry",
]
