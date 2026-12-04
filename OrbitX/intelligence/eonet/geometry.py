"""Small, dependency-free geometry helpers for NASA EONET events.

EONET coordinates are WGS84/EPSG:4326 and use GeoJSON-style longitude-first
ordering.  The helpers here deliberately avoid adding Shapely as a runtime
dependency.  They support the geometry types returned by EONET (Point and
Polygon) plus a few reasonable GeoJSON neighbours for defensive parsing.

Bounding-box filtering is only an initial spatial filter.  It is not exact
national-boundary filtering.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Mapping, Sequence


ALGERIA_BBOX_NOTE = (
    "Algeria filtering uses the requested bounding box only. A bounding-box "
    "match does not prove that an event intersects Algeria's exact national "
    "boundary."
)


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def is_valid_longitude(value: Any) -> bool:
    """Return True for a finite longitude in EPSG:4326 range."""

    return _is_number(value) and math.isfinite(float(value)) and -180.0 <= float(value) <= 180.0


def is_valid_latitude(value: Any) -> bool:
    """Return True for a finite latitude in EPSG:4326 range."""

    return _is_number(value) and math.isfinite(float(value)) and -90.0 <= float(value) <= 90.0


def validate_coordinate_pair(value: Any) -> tuple[bool, str | None]:
    """Validate a single ``[longitude, latitude]`` pair.

    Returns ``(is_valid, error)``.  The error is suitable for normalized output
    and audit reports; it is never used to silently drop source data.
    """

    if not isinstance(value, (list, tuple)):
        return False, "coordinate is not a list/tuple"
    if len(value) < 2:
        return False, "coordinate has fewer than two values"

    longitude, latitude = value[0], value[1]
    if not is_valid_longitude(longitude):
        return False, f"invalid longitude: {longitude!r}"
    if not is_valid_latitude(latitude):
        return False, f"invalid latitude: {latitude!r}"
    return True, None


def _number(value: Any) -> float | None:
    if not _is_number(value) or not math.isfinite(float(value)):
        return None
    return float(value)


def _format_number(value: float) -> str:
    text = f"{value:.12g}"
    if text == "-0":
        return "0"
    return text


@dataclass(frozen=True, slots=True)
class BoundingBox:
    """A WGS84 bounding box using conventional min/max latitude ordering.

    EONET's API parameter order is different: ``min_lon,max_lat,max_lon,min_lat``.
    Use :meth:`from_eonet_order` and :meth:`to_eonet_order` at that boundary so
    the internal representation stays unsurprising.
    """

    min_lon: float
    min_lat: float
    max_lon: float
    max_lat: float

    def __post_init__(self) -> None:
        if not is_valid_longitude(self.min_lon) or not is_valid_longitude(self.max_lon):
            raise ValueError("bounding-box longitudes must be between -180 and 180")
        if not is_valid_latitude(self.min_lat) or not is_valid_latitude(self.max_lat):
            raise ValueError("bounding-box latitudes must be between -90 and 90")
        if self.min_lon > self.max_lon:
            raise ValueError("min_lon must be less than or equal to max_lon")
        if self.min_lat > self.max_lat:
            raise ValueError("min_lat must be less than or equal to max_lat")

    @classmethod
    def from_eonet_order(
        cls,
        min_lon: float,
        max_lat: float,
        max_lon: float,
        min_lat: float,
    ) -> "BoundingBox":
        """Build from EONET's ``min_lon,max_lat,max_lon,min_lat`` order."""

        return cls(
            min_lon=min_lon,
            min_lat=min_lat,
            max_lon=max_lon,
            max_lat=max_lat,
        )

    @classmethod
    def from_value(
        cls,
        value: "BoundingBox | Sequence[float] | str",
    ) -> "BoundingBox":
        """Coerce a bounding box from a model, EONET-order sequence or string."""

        if isinstance(value, cls):
            return value

        values: Sequence[Any]
        if isinstance(value, str):
            parts = [part.strip() for part in value.split(",")]
            if len(parts) != 4:
                raise ValueError(
                    "bbox string must contain four values in EONET order: "
                    "min_lon,max_lat,max_lon,min_lat"
                )
            try:
                values = [float(part) for part in parts]
            except ValueError as exc:
                raise ValueError("bbox values must be numeric") from exc
        else:
            values = value

        if not isinstance(values, Sequence) or isinstance(
            values, (str, bytes, bytearray)
        ):
            raise ValueError("bbox must be a BoundingBox, sequence or string")
        if len(values) != 4:
            raise ValueError(
                "bbox must contain four values in EONET order: "
                "min_lon,max_lat,max_lon,min_lat"
            )
        try:
            min_lon, max_lat, max_lon, min_lat = (float(item) for item in values)
        except (TypeError, ValueError) as exc:
            raise ValueError("bbox values must be numeric") from exc
        return cls.from_eonet_order(
            min_lon=min_lon,
            max_lat=max_lat,
            max_lon=max_lon,
            min_lat=min_lat,
        )

    def to_eonet_order(self) -> tuple[float, float, float, float]:
        """Return coordinates in EONET API bbox order."""

        return (self.min_lon, self.max_lat, self.max_lon, self.min_lat)

    def to_api_value(self) -> str:
        """Format this box for the EONET ``bbox`` query parameter."""

        return ",".join(_format_number(value) for value in self.to_eonet_order())

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-friendly description including EONET order."""

        return {
            "min_lon": self.min_lon,
            "min_lat": self.min_lat,
            "max_lon": self.max_lon,
            "max_lat": self.max_lat,
            "eonet_order": list(self.to_eonet_order()),
            "eonet_order_name": "min_lon,max_lat,max_lon,min_lat",
        }

    def contains_point(self, longitude: float, latitude: float) -> bool:
        """Return True when a valid point lies inside or on the box boundary."""

        return (
            is_valid_longitude(longitude)
            and is_valid_latitude(latitude)
            and self.min_lon <= float(longitude) <= self.max_lon
            and self.min_lat <= float(latitude) <= self.max_lat
        )


#: Initial bounding box supplied by the task.  This is not an exact national
#: boundary and must not be presented as one.
ALGERIA_BBOX = BoundingBox(
    min_lon=-8.7,
    min_lat=18.9,
    max_lon=12.0,
    max_lat=37.1,
)


@dataclass(frozen=True, slots=True)
class GeometryValidation:
    """Result of validating one EONET/GeoJSON geometry object."""

    is_valid: bool
    errors: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "is_valid": self.is_valid,
            "errors": list(self.errors),
            "warnings": list(self.warnings),
        }


def _iter_sequence(value: Any) -> Sequence[Any] | None:
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        return value
    return None


def iter_geometry_coordinate_pairs(geometry: Mapping[str, Any]) -> list[Any]:
    """Return every coordinate pair in a geometry for validation/audit use."""

    geometry_type = geometry.get("type")
    coordinates = geometry.get("coordinates")

    if geometry_type == "Point":
        return [coordinates]
    if geometry_type in {"MultiPoint", "LineString"}:
        sequence = _iter_sequence(coordinates)
        return list(sequence) if sequence is not None else []
    if geometry_type in {"MultiLineString", "Polygon"}:
        result: list[Any] = []
        outer = _iter_sequence(coordinates)
        if outer is not None:
            for part in outer:
                inner = _iter_sequence(part)
                if inner is not None:
                    result.extend(inner)
        return result
    if geometry_type == "MultiPolygon":
        result = []
        polygons = _iter_sequence(coordinates)
        if polygons is not None:
            for polygon in polygons:
                rings = _iter_sequence(polygon)
                if rings is not None:
                    for ring in rings:
                        inner = _iter_sequence(ring)
                        if inner is not None:
                            result.extend(inner)
        return result
    if geometry_type == "GeometryCollection":
        result = []
        geometries = _iter_sequence(geometry.get("geometries"))
        if geometries is not None:
            for child in geometries:
                if isinstance(child, Mapping):
                    result.extend(iter_geometry_coordinate_pairs(child))
        return result
    return []


def _validate_ring(ring: Any, label: str) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    sequence = _iter_sequence(ring)
    if sequence is None:
        return [f"{label} is not a coordinate list"], warnings
    if len(sequence) < 3:
        errors.append(f"{label} has fewer than 3 positions")
        return errors, warnings

    for index, pair in enumerate(sequence):
        valid, error = validate_coordinate_pair(pair)
        if not valid:
            errors.append(f"{label}[{index}]: {error}")

    if sequence:
        valid_first, _ = validate_coordinate_pair(sequence[0])
        valid_last, _ = validate_coordinate_pair(sequence[-1])
        if valid_first and valid_last and sequence[0][0] != sequence[-1][0]:
            warnings.append(f"{label} is not explicitly closed")
        elif valid_first and valid_last and sequence[0][1] != sequence[-1][1]:
            warnings.append(f"{label} is not explicitly closed")
    return errors, warnings


def validate_geometry(geometry: Any) -> GeometryValidation:
    """Validate geometry structure and coordinate ranges without mutating it."""

    if not isinstance(geometry, Mapping):
        return GeometryValidation(
            is_valid=False,
            errors=("geometry is not an object",),
        )

    geometry_type = geometry.get("type")
    if not isinstance(geometry_type, str) or not geometry_type:
        return GeometryValidation(
            is_valid=False,
            errors=("geometry.type is missing or not a string",),
        )

    coordinates = geometry.get("coordinates")
    errors: list[str] = []
    warnings: list[str] = []

    if geometry_type == "Point":
        valid, error = validate_coordinate_pair(coordinates)
        if not valid:
            errors.append(error or "invalid Point coordinate")
    elif geometry_type == "MultiPoint":
        sequence = _iter_sequence(coordinates)
        if sequence is None or not sequence:
            errors.append("MultiPoint coordinates must be a non-empty list")
        else:
            for index, pair in enumerate(sequence):
                valid, error = validate_coordinate_pair(pair)
                if not valid:
                    errors.append(f"coordinates[{index}]: {error}")
    elif geometry_type == "LineString":
        ring_errors, ring_warnings = _validate_ring(coordinates, "coordinates")
        errors.extend(ring_errors)
        warnings.extend(ring_warnings)
    elif geometry_type == "MultiLineString":
        sequence = _iter_sequence(coordinates)
        if sequence is None or not sequence:
            errors.append("MultiLineString coordinates must be a non-empty list")
        else:
            for index, ring in enumerate(sequence):
                ring_errors, ring_warnings = _validate_ring(
                    ring, f"coordinates[{index}]"
                )
                errors.extend(ring_errors)
                warnings.extend(ring_warnings)
    elif geometry_type == "Polygon":
        rings = _iter_sequence(coordinates)
        if rings is None or not rings:
            errors.append("Polygon coordinates must be a non-empty list of rings")
        else:
            for index, ring in enumerate(rings):
                ring_errors, ring_warnings = _validate_ring(
                    ring, f"coordinates[{index}]"
                )
                errors.extend(ring_errors)
                warnings.extend(ring_warnings)
    elif geometry_type == "MultiPolygon":
        polygons = _iter_sequence(coordinates)
        if polygons is None or not polygons:
            errors.append("MultiPolygon coordinates must be a non-empty list")
        else:
            for polygon_index, polygon in enumerate(polygons):
                rings = _iter_sequence(polygon)
                if rings is None or not rings:
                    errors.append(
                        f"coordinates[{polygon_index}] must contain at least one ring"
                    )
                    continue
                for ring_index, ring in enumerate(rings):
                    ring_errors, ring_warnings = _validate_ring(
                        ring,
                        f"coordinates[{polygon_index}][{ring_index}]",
                    )
                    errors.extend(ring_errors)
                    warnings.extend(ring_warnings)
    elif geometry_type == "GeometryCollection":
        geometries = geometry.get("geometries")
        sequence = _iter_sequence(geometries)
        if sequence is None or not sequence:
            errors.append("GeometryCollection.geometries must be a non-empty list")
        else:
            for index, child in enumerate(sequence):
                child_validation = validate_geometry(child)
                errors.extend(
                    f"geometries[{index}]: {error}"
                    for error in child_validation.errors
                )
                warnings.extend(
                    f"geometries[{index}]: {warning}"
                    for warning in child_validation.warnings
                )
    elif coordinates is None:
        errors.append("geometry.coordinates is missing")
    else:
        errors.append(f"unsupported geometry type: {geometry_type!r}")

    return GeometryValidation(
        is_valid=not errors,
        errors=tuple(errors),
        warnings=tuple(warnings),
    )


# ---------------------------------------------------------------------------
# Spatial predicates
# ---------------------------------------------------------------------------


def _point_on_segment(
    x: float,
    y: float,
    ax: float,
    ay: float,
    bx: float,
    by: float,
    tolerance: float = 1e-12,
) -> bool:
    cross = (bx - ax) * (y - ay) - (by - ay) * (x - ax)
    if abs(cross) > tolerance:
        return False
    return (
        min(ax, bx) - tolerance <= x <= max(ax, bx) + tolerance
        and min(ay, by) - tolerance <= y <= max(ay, by) + tolerance
    )


def point_in_ring(longitude: float, latitude: float, ring: Sequence[Any]) -> bool:
    """Ray-casting point-in-ring test; boundary points count as inside."""

    if len(ring) < 3:
        return False

    points: list[tuple[float, float]] = []
    for pair in ring:
        valid, _ = validate_coordinate_pair(pair)
        if not valid:
            continue
        points.append((float(pair[0]), float(pair[1])))
    if len(points) < 3:
        return False

    inside = False
    previous = len(points) - 1
    for current in range(len(points)):
        x1, y1 = points[previous]
        x2, y2 = points[current]

        if _point_on_segment(longitude, latitude, x1, y1, x2, y2):
            return True

        if (y1 > latitude) != (y2 > latitude):
            intersection_x = (x2 - x1) * (latitude - y1) / (y2 - y1) + x1
            if longitude < intersection_x:
                inside = not inside
        previous = current
    return inside


def point_in_polygon(
    longitude: float,
    latitude: float,
    rings: Sequence[Any],
) -> bool:
    """Point-in-polygon with optional inner rings (holes)."""

    if not rings:
        return False
    if not point_in_ring(longitude, latitude, rings[0]):
        return False
    for hole in rings[1:]:
        if point_in_ring(longitude, latitude, hole):
            return False
    return True


def _segment_intersects(
    a: tuple[float, float],
    b: tuple[float, float],
    c: tuple[float, float],
    d: tuple[float, float],
) -> bool:
    def orientation(
        p: tuple[float, float],
        q: tuple[float, float],
        r: tuple[float, float],
    ) -> float:
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    def on_segment(
        p: tuple[float, float],
        q: tuple[float, float],
        r: tuple[float, float],
    ) -> bool:
        return (
            min(p[0], r[0]) - 1e-12 <= q[0] <= max(p[0], r[0]) + 1e-12
            and min(p[1], r[1]) - 1e-12 <= q[1] <= max(p[1], r[1]) + 1e-12
        )

    o1 = orientation(a, b, c)
    o2 = orientation(a, b, d)
    o3 = orientation(c, d, a)
    o4 = orientation(c, d, b)

    if ((o1 > 0 and o2 < 0) or (o1 < 0 and o2 > 0)) and (
        (o3 > 0 and o4 < 0) or (o3 < 0 and o4 > 0)
    ):
        return True
    if abs(o1) < 1e-12 and on_segment(a, c, b):
        return True
    if abs(o2) < 1e-12 and on_segment(a, d, b):
        return True
    if abs(o3) < 1e-12 and on_segment(c, a, d):
        return True
    if abs(o4) < 1e-12 and on_segment(c, b, d):
        return True
    return False


def _bbox_edges(bbox: BoundingBox) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    return [
        ((bbox.min_lon, bbox.min_lat), (bbox.max_lon, bbox.min_lat)),
        ((bbox.max_lon, bbox.min_lat), (bbox.max_lon, bbox.max_lat)),
        ((bbox.max_lon, bbox.max_lat), (bbox.min_lon, bbox.max_lat)),
        ((bbox.min_lon, bbox.max_lat), (bbox.min_lon, bbox.min_lat)),
    ]


def polygon_intersects_bbox(coordinates: Any, bbox: BoundingBox) -> bool:
    """Return True when a polygon's outer ring intersects the bounding box."""

    rings = _iter_sequence(coordinates)
    if rings is None or not rings:
        return False
    outer = rings[0]
    if not _iter_sequence(outer):
        return False

    valid_points: list[tuple[float, float]] = []
    for pair in outer:
        valid, _ = validate_coordinate_pair(pair)
        if valid:
            valid_points.append((float(pair[0]), float(pair[1])))
    if len(valid_points) < 3:
        return False

    for longitude, latitude in valid_points:
        if bbox.contains_point(longitude, latitude):
            return True

    corners = [
        (bbox.min_lon, bbox.min_lat),
        (bbox.min_lon, bbox.max_lat),
        (bbox.max_lon, bbox.min_lat),
        (bbox.max_lon, bbox.max_lat),
    ]
    for corner in corners:
        if point_in_polygon(corner[0], corner[1], rings):
            return True

    for index, point in enumerate(valid_points):
        next_point = valid_points[(index + 1) % len(valid_points)]
        for edge_start, edge_end in _bbox_edges(bbox):
            if _segment_intersects(point, next_point, edge_start, edge_end):
                return True
    return False


def geometry_intersects_bbox(geometry: Any, bbox: BoundingBox = ALGERIA_BBOX) -> bool:
    """Return True if any supported geometry intersects the bounding box."""

    if not isinstance(geometry, Mapping):
        return False

    geometry_type = geometry.get("type")
    coordinates = geometry.get("coordinates")

    if geometry_type == "Point":
        valid, _ = validate_coordinate_pair(coordinates)
        return valid and bbox.contains_point(coordinates[0], coordinates[1])

    if geometry_type == "MultiPoint":
        points = _iter_sequence(coordinates)
        if points is None:
            return False
        return any(
            validate_coordinate_pair(point)[0]
            and bbox.contains_point(point[0], point[1])
            for point in points
        )

    if geometry_type == "Polygon":
        return polygon_intersects_bbox(coordinates, bbox)

    if geometry_type == "MultiPolygon":
        polygons = _iter_sequence(coordinates)
        if polygons is None:
            return False
        return any(polygon_intersects_bbox(polygon, bbox) for polygon in polygons)

    if geometry_type == "GeometryCollection":
        geometries = geometry.get("geometries")
        sequence = _iter_sequence(geometries)
        if sequence is None:
            return False
        return any(geometry_intersects_bbox(child, bbox) for child in sequence)

    # LineString/MultiLineString are not part of the EONET event contract and
    # are not treated as spatial matches for the initial filter.
    return False


def event_intersects_bbox(
    event: Mapping[str, Any],
    bbox: BoundingBox = ALGERIA_BBOX,
) -> bool:
    """Return True if any geometry observation on an event intersects the box."""

    geometries = event.get("geometry")
    sequence = _iter_sequence(geometries)
    if sequence is None:
        return False
    return any(geometry_intersects_bbox(geometry, bbox) for geometry in sequence)


def filter_events_by_bbox(
    events: Sequence[Mapping[str, Any]],
    bbox: BoundingBox = ALGERIA_BBOX,
) -> list[Mapping[str, Any]]:
    """Return events with at least one geometry intersecting the box."""

    return [event for event in events if event_intersects_bbox(event, bbox)]


def geometry_type_counts(events: Sequence[Mapping[str, Any]]) -> dict[str, int]:
    """Count geometry observations by type across events."""

    counts: dict[str, int] = {}
    for event in events:
        geometries = event.get("geometry")
        if not isinstance(geometries, Sequence) or isinstance(
            geometries, (str, bytes, bytearray)
        ):
            continue
        for geometry in geometries:
            if not isinstance(geometry, Mapping):
                geometry_type = "invalid"
            else:
                geometry_type = geometry.get("type")
                if not isinstance(geometry_type, str):
                    geometry_type = "missing"
            counts[geometry_type] = counts.get(geometry_type, 0) + 1
    return counts
