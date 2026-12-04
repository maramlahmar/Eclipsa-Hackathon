"""Tests for pyosmium-backed OSM XML/PBF extraction logic."""

from __future__ import annotations

import json
from pathlib import Path

import pyogrio

from intelligence.geofabrik.service import GeofabrikService

from .conftest import write_osm_xml


def read_layer(config, layer: str):
    return pyogrio.read_dataframe(config.gpkg_path, layer=layer)


def stats_by_layer(result) -> dict[str, object]:
    return {item.layer_name: item for item in result.layers}


def test_osm_xml_nodes_ways_and_multipolygon_relation(config, raw_root: Path):
    write_osm_xml(raw_root / "synthetic.osm")
    result = GeofabrikService(config).process()
    stats = stats_by_layer(result)

    assert stats["settlements"].output_features == 1
    assert stats["healthcare"].output_features == 1
    assert stats["emergency_services"].output_features == 1
    assert stats["forests_vegetation"].output_features == 2
    assert stats["buildings"].output_features == 1
    assert stats["roads"].output_features == 1
    assert stats["waterways"].output_features == 1

    forests = read_layer(config, "forests_vegetation")
    assert "100" in set(forests["osm_id"])
    assert "200" in set(forests["osm_id"])
    relation_row = forests[forests["osm_id"] == "200"].iloc[0]
    assert relation_row["osm_type"] == "relation"
    assert relation_row["geometry_type"] == "Polygon"
    assert json.loads(relation_row["osm_tags"])["natural"] == "wood"


def test_osm_area_and_way_do_not_duplicate_closed_features(config, raw_root: Path):
    write_osm_xml(raw_root / "synthetic.osm")
    result = GeofabrikService(config).process(categories=["forests_vegetation", "buildings"])
    stats = stats_by_layer(result)

    assert stats["forests_vegetation"].duplicates_removed == 0
    assert stats["buildings"].duplicates_removed == 0
    assert len(read_layer(config, "forests_vegetation")) == 2
    assert len(read_layer(config, "buildings")) == 1
