"""Tests for tag classification and geometry validation."""

from __future__ import annotations

from shapely.geometry import GeometryCollection, LineString, MultiPolygon, Point, Polygon

from intelligence.geofabrik.categories import (
    CATEGORY_BY_KEY,
    MODULE_LAYERS,
    classify_tags,
    normalise_geometry_family,
)
from intelligence.geofabrik.geometry import (
    bounds_contain_algeria_bbox,
    bounds_intersect_algeria,
    intersects_algeria,
    validate_geometry,
)


def test_settlement_tags_and_geometry_families():
    keys = classify_tags(
        {"place": "city"},
        source_layer="osm_nodes",
        geometry_family="point",
    )
    assert "settlements" in keys
    assert "settlements" not in classify_tags(
        {"place": "suburb"},
        source_layer="osm_nodes",
        geometry_family="point",
    )
    assert "settlements" not in classify_tags(
        {"place": "city"},
        source_layer="osm_ways",
        geometry_family="line",
    )


def test_healthcare_emergency_forests_and_water_tags():
    assert "healthcare" in classify_tags(
        {"amenity": "hospital"}, source_layer="osm_nodes", geometry_family="point"
    )
    assert "emergency_services" in classify_tags(
        {"amenity": "fire_station"},
        source_layer="osm_nodes",
        geometry_family="point",
    )
    assert "forests_vegetation" in classify_tags(
        {"natural": "wood"}, source_layer="osm_areas", geometry_family="polygon"
    )
    assert "water_bodies" in classify_tags(
        {"natural": "water"},
        source_layer="osm_areas",
        geometry_family="polygon",
    )
    assert "waterways" in classify_tags(
        {"waterway": "stream"},
        source_layer="osm_ways",
        geometry_family="line",
    )


def test_fclass_fallback_and_layer_implication():
    assert "settlements" in classify_tags(
        {"fclass": "village"},
        source_layer="gis_osm_places_free",
        geometry_family="point",
    )
    assert "buildings" in classify_tags(
        {},
        source_layer="gis_osm_buildings_a_free",
        geometry_family="polygon",
    )
    assert "protected_areas" in classify_tags(
        {},
        source_layer="protected_areas",
        geometry_family="polygon",
    )


def test_geometry_family_normalisation():
    assert normalise_geometry_family("MultiPoint") == "point"
    assert normalise_geometry_family("MultiLineString") == "line"
    assert normalise_geometry_family("MultiPolygon") == "polygon"
    assert normalise_geometry_family("GeometryCollection") is None


def test_valid_point_line_polygon_and_multipolygon_are_preserved():
    point = validate_geometry(Point(3.0, 36.7))
    line = validate_geometry(LineString([(2.0, 36.0), (3.0, 36.7)]))
    polygon = validate_geometry(
        Polygon([(2.0, 36.0), (2.1, 36.0), (2.1, 36.1), (2.0, 36.0)])
    )
    multipolygon = validate_geometry(
        MultiPolygon(
            [
                Polygon([(2.0, 36.0), (2.1, 36.0), (2.1, 36.1), (2.0, 36.0)]),
                Polygon([(3.0, 36.0), (3.1, 36.0), (3.1, 36.1), (3.0, 36.0)]),
            ]
        )
    )
    for result in (point, line, polygon, multipolygon):
        assert result.is_valid
        assert result.geometry is not None
        assert not result.repaired


def test_self_intersection_is_repaired_and_flagged():
    bowtie = Polygon(
        [
            (3.6, 36.6),
            (3.7, 36.7),
            (3.6, 36.7),
            (3.7, 36.6),
            (3.6, 36.6),
        ]
    )
    result = validate_geometry(bowtie)
    assert result.is_valid
    assert result.repaired
    assert result.geometry is not None
    assert result.geometry.is_valid
    assert any("repaired" in warning for warning in result.warnings)


def test_invalid_coordinates_and_empty_geometry_are_excluded():
    out_of_range = validate_geometry(Point(200.0, 100.0))
    assert not out_of_range.is_valid
    assert any("longitude" in error or "latitude" in error for error in out_of_range.errors)

    empty = validate_geometry(Polygon())
    assert not empty.is_valid
    assert not validate_geometry(None).is_valid
    assert not validate_geometry(GeometryCollection()).is_valid


def test_algeria_bbox_helpers():
    assert intersects_algeria(Point(3.0, 36.7))
    assert not intersects_algeria(Point(100.0, 0.0))
    assert bounds_intersect_algeria((-8.7, 18.9, 12.0, 37.1))
    assert bounds_contain_algeria_bbox((-8.8, 18.8, 12.1, 37.2))
    assert not bounds_contain_algeria_bbox((0.0, 30.0, 5.0, 37.0))


def test_module_mapping_covers_required_modules():
    assert set(MODULE_LAYERS) == {
        "P01_FIREFINGERPRINT",
        "P02_FIREFUTURE",
        "P04_DRONE_GUARDIAN",
        "P05_SMARTSWEEP",
    }
    assert "forests_vegetation" in MODULE_LAYERS["P01_FIREFINGERPRINT"]["layers"]
    assert "healthcare" in MODULE_LAYERS["P02_FIREFUTURE"]["layers"]
    assert "air_transport" in MODULE_LAYERS["P04_DRONE_GUARDIAN"]["layers"]
    assert "waterways" in MODULE_LAYERS["P05_SMARTSWEEP"]["layers"]
    assert CATEGORY_BY_KEY["buildings"].geometry_families == frozenset({"polygon"})
