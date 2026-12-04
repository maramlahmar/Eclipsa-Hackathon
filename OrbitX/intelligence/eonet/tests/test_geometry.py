"""Tests for the dependency-free EONET geometry helpers."""

from __future__ import annotations

from intelligence.eonet.geometry import (
    ALGERIA_BBOX,
    BoundingBox,
    geometry_intersects_bbox,
    validate_geometry,
)


def test_bounding_box_eonet_order_and_validation():
    box = BoundingBox.from_eonet_order(-8.7, 37.1, 12.0, 18.9)

    assert box.min_lon == -8.7
    assert box.min_lat == 18.9
    assert box.max_lon == 12.0
    assert box.max_lat == 37.1
    assert box.to_eonet_order() == (-8.7, 37.1, 12.0, 18.9)
    assert box.to_api_value() == "-8.7,37.1,12,18.9"
    assert box.contains_point(3.0, 36.7) is True
    assert box.contains_point(3.0, 10.0) is False


def test_point_geometry_intersects_algeria_bbox():
    point = {"type": "Point", "coordinates": [3.0, 36.7]}
    outside = {"type": "Point", "coordinates": [-100.0, 40.0]}

    assert geometry_intersects_bbox(point, ALGERIA_BBOX) is True
    assert geometry_intersects_bbox(outside, ALGERIA_BBOX) is False


def test_polygon_inside_crossing_and_outside_algeria_bbox():
    inside = {
        "type": "Polygon",
        "coordinates": [
            [
                [2.8, 36.5],
                [3.2, 36.5],
                [3.2, 36.9],
                [2.8, 36.9],
                [2.8, 36.5],
            ]
        ],
    }
    crossing = {
        "type": "Polygon",
        "coordinates": [
            [
                [11.5, 36.5],
                [13.0, 36.5],
                [13.0, 38.0],
                [11.5, 38.0],
                [11.5, 36.5],
            ]
        ],
    }
    surrounding = {
        "type": "Polygon",
        "coordinates": [
            [
                [-10.0, 18.0],
                [13.0, 18.0],
                [13.0, 38.0],
                [-10.0, 38.0],
                [-10.0, 18.0],
            ]
        ],
    }
    outside = {
        "type": "Polygon",
        "coordinates": [
            [
                [100.0, 0.0],
                [101.0, 0.0],
                [101.0, 1.0],
                [100.0, 1.0],
                [100.0, 0.0],
            ]
        ],
    }

    assert geometry_intersects_bbox(inside, ALGERIA_BBOX) is True
    assert geometry_intersects_bbox(crossing, ALGERIA_BBOX) is True
    assert geometry_intersects_bbox(surrounding, ALGERIA_BBOX) is True
    assert geometry_intersects_bbox(outside, ALGERIA_BBOX) is False


def test_invalid_coordinates_are_reported_not_dropped():
    invalid_point = {"type": "Point", "coordinates": [200.0, 100.0]}
    validation = validate_geometry(invalid_point)

    assert validation.is_valid is False
    assert validation.errors
    assert geometry_intersects_bbox(invalid_point, ALGERIA_BBOX) is False


def test_invalid_polygon_structure_is_reported():
    invalid_polygon = {
        "type": "Polygon",
        "coordinates": [[[2.8, 36.5], [3.2, 36.5]]],
    }
    validation = validate_geometry(invalid_polygon)

    assert validation.is_valid is False
    assert any("fewer than 3" in error for error in validation.errors)
